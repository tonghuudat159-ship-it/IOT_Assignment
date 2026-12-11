// Offline checks of the exported graph and its actual JavaScript filters.
// These do not simulate the CoreIOT alarm service or prove hardware acceptance.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const file = process.env.C03_EXPORT || path.join(__dirname, '../../coreiot/rule_chains/dht20_threshold_rulechain.json');
const chain = JSON.parse(fs.readFileSync(file, 'utf8'));
const nodes = chain.metadata.nodes;
const edges = chain.metadata.connections;
const index = name => nodes.findIndex(n => n.name === name);
const run = (node, msg) => new Function('msg', 'metadata', 'msgType', node.configuration.jsScript)(msg, {}, 'POST_TELEMETRY_REQUEST');
const targets = (from, type) => edges.filter(e => e.fromIndex === from && e.type === type).map(e => e.toIndex);

test('non-root graph preserves telemetry, attributes and RPC paths', () => {
    assert.equal(chain.ruleChain.root, false);
    assert.equal(chain.ruleChain.debugMode, false);
    assert.equal(nodes.length, 13);
    for (const node of nodes) {
        assert.ok(!node.debugSettings?.allEnabled && !node.debugSettings?.failuresEnabled);
    }
    assert.equal(chain.metadata.firstNodeIndex, index('Message type'));
    for (const [type, name] of [['Post telemetry', 'Save telemetry'], ['Post attributes', 'Save client attributes'], ['RPC Request to Device', 'Preserve RPC routing']]) {
        assert.deepEqual(targets(index('Message type'), type), [index(name)]);
    }
    for (const edge of edges) {
        assert.ok(nodes[edge.fromIndex] && nodes[edge.toIndex]);
        assert.notEqual(edge.fromIndex, edge.toIndex);
    }
    assert.equal(nodes.some(n => /Notification|Email|SMS|RestApi/i.test(n.type)), false);
});

for (const [key, title, low, high, threshold, unit, severity] of [
    ['temperature_c', 'Temperature', -40, 80, 35, '°C', 'MAJOR'],
    ['humidity_pct', 'Humidity', 0, 100, 80, '% RH', 'MINOR']]) {
    test(`${key}: invalid/missing values have no alarm-action path`, () => {
        const valid = nodes[index(`Valid ${key}`)];
        for (const value of [undefined, null, true, false, String(threshold), NaN, Infinity, low-1, high+1]) {
            assert.equal(run(valid, {[key]: value}), false);
        }
        assert.equal(run(valid, {}), false);
        assert.equal(valid.configuration.scriptLang, 'JS');
        assert.deepEqual(targets(index(`Valid ${key}`), 'False'), []);
        assert.deepEqual(targets(index(`Valid ${key}`), 'Failure'), []);
    });
    test(`${key}: boundary creates alarm; valid lower reading clears same alarm type`, () => {
        const validIndex = index(`Valid ${key}`);
        const highIndex = index(`${title} >= ${threshold} ${unit}`);
        const createIndex = index(`Create ${title.toLowerCase()} alarm`);
        const clearIndex = index(`Clear ${title.toLowerCase()} alarm`);
        assert.deepEqual(targets(index('Save telemetry'), 'Success').includes(validIndex), true);
        assert.deepEqual(targets(validIndex, 'True'), [highIndex]);
        assert.deepEqual(targets(highIndex, 'True'), [createIndex]);
        assert.deepEqual(targets(highIndex, 'False'), [clearIndex]);
        for (const value of [low, threshold-0.1, threshold, high]) {
            assert.equal(run(nodes[validIndex], {[key]: value}), true);
            assert.equal(run(nodes[highIndex], {[key]: value}), value >= threshold);
        }
        const create = nodes[createIndex].configuration;
        const clear = nodes[clearIndex].configuration;
        assert.equal(create.alarmType, `IoT261 ${title} High`);
        assert.equal(create.alarmType, clear.alarmType);
        assert.equal(create.severity, severity);
        assert.equal(create.propagate, false);
        assert.equal(create.propagateToOwner, false);
        assert.equal(create.propagateToTenant, false);
        assert.equal(create.scriptLang, 'JS');
        assert.equal(clear.scriptLang, 'JS');
        const details = new Function('msg', 'metadata', 'msgType', create.alarmDetailsBuildJs)({[key]: threshold}, {}, 'POST_TELEMETRY_REQUEST');
        assert.deepEqual(details, {telemetryKey: key, value: threshold, threshold, unit});
    });
}
