// Compile/link probe; never upload. No model, tensors or inference task.
#include <Arduino.h>
#include <TensorFlowLite_ESP32.h>
#include <tensorflow/lite/micro/micro_error_reporter.h>
#include <tensorflow/lite/micro/all_ops_resolver.h>
#include <tensorflow/lite/micro/micro_interpreter.h>

namespace {
volatile bool runApiProbe = false;

void exerciseTinymlApis() {
    tflite::MicroErrorReporter reporter;
    tflite::AllOpsResolver resolver;
    tflite::ErrorReporter& errorReporter = reporter;
    errorReporter.Report("Compile/link probe only");
    (void)resolver;
}
}

void setup() {
    if (runApiProbe) {
        exerciseTinymlApis();
    }
}

void loop() {}
