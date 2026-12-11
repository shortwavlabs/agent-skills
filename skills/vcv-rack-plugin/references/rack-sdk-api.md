# Rack SDK API reference

Names below were checked against the Rack SDK 2.6.6 headers (`$RACK_DIR/include`). For anything not listed, read
the header rather than guessing: `engine/Module.hpp`, `engine/Port.hpp`, `dsp/*.hpp`, `simd/*.hpp`, `math.hpp`,
`string.hpp`, `helpers.hpp`, `componentlibrary.hpp`. Plugin code includes `<rack.hpp>` (usually through its own
`plugin.hpp`) and uses `using namespace rack;`.

## Module

| Member | Use |
|---|---|
| `params[id]`, `inputs[id]`, `outputs[id]`, `lights[id]` | Arrays sized by `config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN)` |
| `void process(const ProcessArgs& args) override` | Once per sample. `args.sampleRate`, `args.sampleTime` (1 / rate), `args.frame` (sample counter) |
| `configParam`, `configSwitch`, `configButton`, `configInput`, `configOutput`, `configLight`, `configBypass` | Declare controls, in the constructor ([module-template.md](module-template.md#configparam-and-friends)) |
| `getParamQuantity(id)`, `getInputInfo(id)`, `getOutputInfo(id)` | Adjust display, snapping, randomization, descriptions |
| `json_t* dataToJson()`, `void dataFromJson(json_t*)` | Custom state, with Jansson; validate on read |
| `leftExpander`, `rightExpander` | `module`, `moduleId`, `producerMessage`, `consumerMessage`, `requestMessageFlip()` ([realtime-patterns.md](realtime-patterns.md#expander-messages)) |
| `model`, `id` | The module's `Model*` (compare with `modelX` to identify a neighbour) and its patch ID |
| `createPatchStorageDirectory()`, `getPatchStorageDirectory()` | Per-patch files. Throws before the module is added: use in `onAdd()` and `onSave()`, not the constructor |

## Events

<!-- harness: tests/snippets.cpp#events -->
```cpp
struct EventsExample : Module {
	float sampleRate = 48000.f;

	void onReset(const ResetEvent& e) override {
		Module::onReset(e);  // resets params to their defaults; then reset custom state
	}
	void onRandomize(const RandomizeEvent& e) override {
		Module::onRandomize(e);  // randomizes params whose randomizeEnabled is true
	}
	void onSampleRateChange(const SampleRateChangeEvent& e) override {
		sampleRate = e.sampleRate;  // also called once when the module is added to the engine
	}
	void onAdd(const AddEvent& e) override {}            // after the module joins the engine (and after dataFromJson)
	void onRemove(const RemoveEvent& e) override {}      // before it leaves the engine
	void onBypass(const BypassEvent& e) override {}
	void onUnBypass(const UnBypassEvent& e) override {}
	void onExpanderChange(const ExpanderChangeEvent& e) override {
		// e.side: 0 = left, 1 = right. Engine thread at the start of a block, or UI thread with the engine
		// locked when a neighbour is removed; never during process().
	}
	void onPortChange(const PortChangeEvent& e) override {
		// e.connecting, e.type (Port::INPUT or Port::OUTPUT), e.portId
	}
	void onSave(const SaveEvent& e) override {}          // before the patch is saved: flush patch-storage files here
};
```

The no-argument forms (`onReset()`, `onSampleRateChange()`, `onAdd()`, `onRemove()`, `onRandomize()`) are
deprecated, and `onBypass()` takes a `BypassEvent`, not a `bool`.

## Port, Param, Light

| Call | Behaviour |
|---|---|
| `getVoltage(c = 0)`, `setVoltage(v, c = 0)` | One channel |
| `getPolyVoltage(c)` | Channel 0 if the cable is mono (broadcast), else channel `c` |
| `getNormalVoltage(normal, c = 0)`, `getNormalPolyVoltage(normal, c)` | `normal` when unpatched |
| `getVoltageSum()` | Sum of all channels: mix polyphonic audio into a mono input |
| `getChannels()`, `isConnected()`, `isMonophonic()`, `isPolyphonic()` | Unpatched ports have 0 channels |
| `setChannels(n)` | Outputs: sets the count (0 becomes 1) and zeroes channels above it; does nothing if unpatched |
| `getVoltageSimd<float_4>(c)`, `getPolyVoltageSimd<float_4>(c)`, `setVoltageSimd(v, c)` | Four channels from `c` |
| `getVoltages(firstChannel = 0)` | Pointer to the voltage array, from `firstChannel` |
| `readVoltages(float* v)`, `writeVoltages(const float* v)`, `clearVoltages()` | Copy all channels out or in; zero them |
| `params[id].getValue()`, `setValue(v)` | Raw param value (not the display value) |
| `lights[id].setBrightness(b)`, `setBrightnessSmooth(b, deltaTime)`, `getBrightness()` | 0 to 1 |

Each sample the engine copies a cable's channels from the output to the input, replacing NaN and infinity with 0
and zeroing the input's channels above the cable's count. Several cables into one input are summed (a mono cable
is added to every channel).

## Widgets and menus

| Helper | Use |
|---|---|
| `createPanel(lightSvg)`, `createPanel(lightSvg, darkSvg)` | Panel from `asset::plugin(pluginInstance, "res/X.svg")` |
| `createParam<T>`, `createParamCentered<T>`, `createInput*`, `createOutput*`, `createLight*`, `createLightParam*`, `createWidget*` | Place components; positions in pixels, usually `mm2px(Vec(x, y))` |
| `appendContextMenu(Menu* menu)` | Override in the `ModuleWidget`; `getModule<T>()` gives the module or null |
| `createMenuLabel`, `createMenuItem`, `createCheckMenuItem`, `createSubmenuItem` | Menu items |
| `createBoolMenuItem`, `createIndexSubmenuItem` | Menu items for module state, through getter and setter callbacks: use them with `std::atomic` fields that `process()` reads ([realtime-patterns.md](realtime-patterns.md#values-for-the-ui)) |
| `createBoolPtrMenuItem`, `createIndexPtrSubmenuItem` | The same through a raw pointer, read and written plainly: only for state `process()` never touches |

Constants: `RACK_GRID_WIDTH` = 15 px (1 HP = 5.08 mm), `RACK_GRID_HEIGHT` = 380 px (128.5 mm),
`PORT_MAX_CHANNELS` = 16. `mm2px()` uses 75 px per inch. Components: [component-library.md](component-library.md);
panels and drawing: [panel-design.md](panel-design.md).

## dsp, simd, math, string, asset

- `dsp`: filters, triggers, MinBLEP, resampling, FFT, ring buffers; see the verified list in
  [dsp-patterns.md](dsp-patterns.md). Signatures that trip people up: `BiquadFilter::setParameters(type, f, Q, V)`
  with `f` normalized to the sample rate; `RCFilter::setCutoffFreq(f)` (normalized) and `process(x)` returning
  `void`; `SlewLimiter::setRiseFall(rise, fall)` in units per second with `process(deltaTime, in)`;
  `ExponentialFilter::process(deltaTime, in)`; `SchmittTrigger::process(in, low, high)` returning true on a rising
  edge; `PulseGenerator::trigger(duration)` and `process(deltaTime)`.
- `simd`: `float_4`, `int32_4`; `pow`, `exp`, `log`, `sin`, `cos`, `tan`, `sqrt`, `floor`, `fmod`, `clamp`,
  `ifelse`, `movemask`. No `simd::exp2`: use `dsp::exp2_taylor5` or `simd::pow(2.f, x)`.
- `math`: `clamp`, `rescale` (not clamped), `crossfade`, `interpolateLinear`, `isNear`, `eucMod`, `Vec`, `Rect`.
- `string`: `string::f` (printf-style), `lowercase`, `uppercase`, `trim`, `truncate`.
- `asset`: `asset::plugin(pluginInstance, path)` for files shipped in the package; `asset::user(path)` for the
  user folder; `asset::system(path)` for Rack's own files.

<!-- harness: tests/snippets.cpp#helpers -->
```cpp
void helpers(float x, float cv, float a, float b, float t) {
	float unit = math::rescale(cv, -5.f, 5.f, 0.f, 1.f);       // bipolar CV to 0..1 (not clamped)
	float bounded = math::clamp(x, -10.f, 10.f);
	float mix = math::crossfade(a, b, t);                       // a + (b - a) * t
	float fastHz = dsp::FREQ_C4 * dsp::exp2_taylor5(cv);       // fast 2^x approximation
	float curve = dsp::quadraticBipolar(x);                     // sign(x) * x^2, for attenuverter feel
	float safe = std::isfinite(x) ? x : 0.f;                    // never output NaN or infinity
	std::string label = string::f("%.2f V", x);                 // printf-style formatting
	(void) unit; (void) bounded; (void) mix; (void) fastHz; (void) curve; (void) safe; (void) label;
}
```

## JSON (Jansson)

<!-- harness: tests/snippets.cpp#json -->
```cpp
json_t* saveState(float gain, int mode, const std::string& path, bool enabled) {
	json_t* rootJ = json_object();
	json_object_set_new(rootJ, "gain", json_real(gain));
	json_object_set_new(rootJ, "mode", json_integer(mode));
	json_object_set_new(rootJ, "path", json_string(path.c_str()));
	json_object_set_new(rootJ, "enabled", json_boolean(enabled));
	return rootJ;
}
```

Read with `json_object_get`, then check the type (`json_is_real`, `json_is_integer`, `json_is_number`,
`json_is_string`, `json_is_boolean`) before `json_real_value`, `json_integer_value`, `json_number_value`,
`json_string_value` or `json_is_true`. A validated example is `Sampler::dataFromJson` in
[module-template.md](module-template.md).
