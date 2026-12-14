#include "dht_inference.h"

#include <Arduino.h>
#include <cmath>
#include <TensorFlowLite_ESP32.h>
#include <tensorflow/lite/c/builtin_op_data.h>
#include <tensorflow/lite/kernels/internal/common.h>
#include <tensorflow/lite/kernels/internal/quantization_util.h>
#include <tensorflow/lite/micro/kernels/kernel_util.h>
#include <tensorflow/lite/micro/micro_error_reporter.h>
#include <tensorflow/lite/micro/micro_interpreter.h>
#include <tensorflow/lite/micro/micro_mutable_op_resolver.h>
#include <tensorflow/lite/schema/schema_generated.h>

namespace {
// Khang's model header begins with the byte array. Align it for FlatBuffers.
alignas(16)
#include "dht_anomaly_model.local.h"
static_assert(sizeof(dht_anomaly_model_tflite) == 3568, "Check model revision");
alignas(16) uint8_t arena[16 * 1024];
tflite::MicroInterpreter* runtime = nullptr;

// TensorFlowLite_ESP32 1.0.0 uses one multiplier per dense layer. This model
// has symmetric int8 weights with a separate scale for each output channel.
// Only the three single-batch dense layers of the pinned model use this adapter.
TfLiteStatus dense(TfLiteContext* context, TfLiteNode* node) {
    const auto* tensors = tflite::GetModel(dht_anomaly_model_tflite)
                              ->subgraphs()->Get(0)->tensors();
    const auto* input = tflite::micro::GetEvalInput(context, node, 0);
    const auto* weights = tflite::micro::GetEvalInput(context, node, 1);
    const auto* bias = tflite::micro::GetEvalInput(context, node, 2);
    auto* output = tflite::micro::GetEvalOutput(context, node, 0);
    const auto* iq = tensors->Get(node->inputs->data[0])->quantization();
    const auto* wq = tensors->Get(node->inputs->data[1])->quantization();
    const auto* oq = tensors->Get(node->outputs->data[0])->quantization();
    const auto activation = static_cast<TfLiteFullyConnectedParams*>(node->builtin_data)->activation;
    const int channels = weights->dims->data[0];
    const int width = weights->dims->data[1];
    if (input->type != kTfLiteInt8 || weights->type != kTfLiteInt8 ||
        output->type != kTfLiteInt8 || bias->type != kTfLiteInt32 ||
        input->dims->data[0] != 1 || input->dims->data[1] != width ||
        output->dims->data[1] != channels || bias->dims->data[0] != channels ||
        wq->quantized_dimension() != 0 || int(wq->scale()->size()) != channels ||
        (activation != kTfLiteActNone && activation != kTfLiteActRelu)) return kTfLiteError;

    const int input_zero = iq->zero_point()->Get(0);
    const int output_zero = oq->zero_point()->Get(0);
    const int lower = activation == kTfLiteActRelu ? output_zero : -128;
    for (int row = 0; row < channels; ++row) {
        int32_t acc = bias->data.i32[row];
        for (int col = 0; col < width; ++col) {
            acc += (input->data.int8[col] - input_zero) * weights->data.int8[row * width + col];
        }
        const double scale = double(iq->scale()->Get(0)) * wq->scale()->Get(row) /
                             oq->scale()->Get(0);
        int32_t multiplier;
        int shift;
        tflite::QuantizeMultiplier(scale, &multiplier, &shift);
        // Requantize once to match the LiteRT reference for this int8 model.
        const int bits = 31 - shift;
        const int64_t scaled = int64_t(acc) * multiplier + (int64_t(1) << (bits - 1));
        const int value = int(scaled >> bits) + output_zero;
        output->data.int8[row] = constrain(value, lower, 127);
    }
    return kTfLiteOk;
}
}

bool init_inference() {
    const auto* model = tflite::GetModel(dht_anomaly_model_tflite);
    if (model->version() != TFLITE_SCHEMA_VERSION) return false;
    static tflite::MicroErrorReporter reporter;
    static tflite::MicroMutableOpResolver<4> ops;
    const auto per_channel = tflite::micro::RegisterOp(nullptr, nullptr, dense);
    if (ops.AddQuantize() != kTfLiteOk || ops.AddFullyConnected(per_channel) != kTfLiteOk ||
        ops.AddLogistic() != kTfLiteOk || ops.AddDequantize() != kTfLiteOk) return false;
    static tflite::MicroInterpreter interpreter(model, ops, arena, sizeof(arena), &reporter);
    if (interpreter.AllocateTensors() != kTfLiteOk ||
        interpreter.inputs_size() != 1 || interpreter.outputs_size() != 1) return false;
    const auto* in = interpreter.input(0);
    const auto* out = interpreter.output(0);
    if (!in || !out || in->type != kTfLiteFloat32 || out->type != kTfLiteFloat32 ||
        in->bytes != sizeof(float) * 2 || out->bytes != sizeof(float)) return false;
    runtime = &interpreter;
    // Offline LiteRT reference outputs. Never publish the startup checks.
    float low, high;
    if (!infer_dht(26.4f, 58.2f, low) || !infer_dht(80, 60, high) ||
        std::fabs(low - 0.0859375f) > 1.0f / 256 ||
        std::fabs(high - 0.73828125f) > 1.0f / 256) {
        Serial.println("[TinyML] Reference mismatch");
        runtime = nullptr;
        return false;
    }
    Serial.printf("[TinyML] arena used: %u bytes\n", unsigned(runtime->arena_used_bytes()));
    return true;
}

bool infer_dht(float temperature, float humidity, float& score) {
    if (!runtime) return false;
    float* input = runtime->input(0)->data.f;
    input[0] = (temperature - temperature_mean) / temperature_std;
    input[1] = (humidity - humidity_mean) / humidity_std;
    if (runtime->Invoke() != kTfLiteOk) return false;
    score = runtime->output(0)->data.f[0];
    return std::isfinite(score) && score >= 0 && score <= 1;
}
