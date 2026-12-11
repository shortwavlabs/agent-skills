# Panel design

## SVG panels

- Units are millimetres. Height is 128.5 mm; width is a multiple of 5.08 mm (1 HP): 4 HP = 20.32 mm,
  6 HP = 30.48 mm, 8 HP = 40.64 mm, 10 HP = 50.8 mm, 12 HP = 60.96 mm.
- Set the document size in mm (Inkscape: Document Properties) with a 5.08 mm grid for alignment.
- Rack renders SVG with NanoSVG: convert text to paths (Path > Object to Path), use inline `fill`/`stroke`
  attributes rather than CSS, and keep gradients to simple two-stop linear ones.
- Fonts converted to paths still carry their licence: record the font with the other reused assets
  ([examples.md](examples.md#recording-reuse)).

## Placing components with mm2px

Widget positions are in Rack pixels. Measure positions in millimetres from the panel's top-left corner, exactly
as the SVG shows them, and convert with `mm2px()`:

<!-- harness: src/Vco.cpp#mm2px -->
```cpp
addParam(createParamCentered<RoundBlackKnob>(mm2px(Vec(10.16, 28.0)), module, Vco::PITCH_PARAM));
addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 64.0)), module, Vco::PITCH_INPUT));
```

`create*Centered` puts the component's centre at the point; `create*` puts its top-left corner there. Screws sit
at `Vec(RACK_GRID_WIDTH, 0)` and `Vec(RACK_GRID_WIDTH, RACK_GRID_HEIGHT - RACK_GRID_WIDTH)` (pixels). The full
widget is in [module-template.md](module-template.md#the-widget-srcsamplercpp).

## Generating code from a components layer

`$RACK_DIR/helper.py createmodule <module slug> [res/<Module>.svg] [src/<Module>.cpp]` reads a layer named
`components` from the panel and generates the module source. It is interactive: it prompts for the module's name,
description and tags, adds the module to `plugin.json` (rewriting the file with two-space indentation, so review
the diff), asks before overwriting an existing source file, and prints the `extern Model*` and `addModel` lines
for you to add to `src/plugin.hpp` and `src/plugin.cpp`. Check the project's layout first
([SKILL.md](../SKILL.md#1-detect-the-layout-before-generating-or-registering-anything)).

In the `components` layer, colour each placeholder by kind; the label (Object Properties) gives the enum name:

| Kind | Fill colour | Generated |
|---|---|---|
| Param | `#ff0000` | `<LABEL>_PARAM`, default class `RoundBlackKnob` |
| Input | `#00ff00` | `<LABEL>_INPUT`, `PJ301MPort` |
| Output | `#0000ff` | `<LABEL>_OUTPUT`, `PJ301MPort` |
| Light | `#ff00ff` | `<LABEL>_LIGHT`, `MediumLight<RedLight>` |
| Custom widget | `#ffff00` | a `createWidget` call to fill in |

- Circles and ellipses generate `create*Centered(mm2px(Vec(cx, cy)))`; rectangles generate `create*` at the
  top-left corner (and record the size).
- `LABEL#ClassName` chooses the class, for example `FREQ#RoundLargeBlackKnob`.
- Components are numbered top to bottom, then left to right. Hide the layer before saving the panel.
- The generated enums end in `PARAMS_LEN`, `INPUTS_LEN`, `OUTPUTS_LEN`, `LIGHTS_LEN`.

## Light and dark panels

<!-- harness: tests/snippets.cpp#themed-widget -->
```cpp
struct ThemedExampleWidget : ModuleWidget {
	ThemedExampleWidget(ConfigExample* module) {
		setModule(module);
		setPanel(createPanel(
			asset::plugin(pluginInstance, "res/MyModule.svg"),
			asset::plugin(pluginInstance, "res/MyModule-dark.svg")));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(10.16, 64.0)), module, ConfigExample::AUDIO_INPUT));
	}
};
```

Custom drawing can follow the user's setting:

<!-- harness: tests/snippets.cpp#theme -->
```cpp
bool darkPanels() {
	return settings::preferDarkPanels;  // the user's "Use dark panels if available" setting
}
```

## Custom displays

<!-- harness: tests/snippets.cpp#display -->
```cpp
// The module captures 64 samples, one every 8 frames, and publishes them as one frame.
struct ScopeModule : Module {
	enum InputId { SIGNAL_INPUT, INPUTS_LEN };
	SnapshotBuffer<64> scope;
	int index = 0;
	dsp::ClockDivider divider;

	ScopeModule() {
		config(0, INPUTS_LEN, 0, 0);
		divider.setDivision(8);
	}

	void process(const ProcessArgs& args) override {
		if (!divider.process())
			return;
		scope.writeBuffer()[index++] = inputs[SIGNAL_INPUT].getVoltage();
		if (index == 64) {
			index = 0;
			scope.publish();
		}
	}
};

// Draws the newest complete frame; only this UI-thread widget calls latest().
struct ScopeDisplay : Widget {
	ScopeModule* module = nullptr;

	void drawLayer(const DrawArgs& args, int layer) override {
		// Layer 1 is drawn on top of the room lighting, so it stays bright with the lights dimmed.
		if (layer == 1 && module) {
			const float* values = module->scope.latest();
			nvgBeginPath(args.vg);
			for (int i = 0; i < 64; i++) {
				float x = box.size.x * i / 63;
				float y = box.size.y * (0.5f - 0.1f * math::clamp(values[i], -5.f, 5.f));
				if (i == 0)
					nvgMoveTo(args.vg, x, y);
				else
					nvgLineTo(args.vg, x, y);
			}
			nvgStrokeColor(args.vg, nvgRGB(0x29, 0xb2, 0xef));
			nvgStrokeWidth(args.vg, 1.5f);
			nvgStroke(args.vg);
		}
		Widget::drawLayer(args, layer);
	}
};

// In the ModuleWidget constructor (module is null in the module browser):
void addScope(ModuleWidget* mw, ScopeModule* module) {
	ScopeDisplay* scope = createWidget<ScopeDisplay>(mm2px(Vec(2.0, 14.0)));
	scope->box.size = mm2px(Vec(16.32, 20.0));
	scope->module = module;
	mw->addChild(scope);
}
```

Rack draws layer 1 after dimming the rack for its room-brightness setting, so lights and displays drawn there stay
bright. The trace crosses threads through `SnapshotBuffer` ([realtime-patterns.md](realtime-patterns.md#values-for-the-ui)):
the engine publishes whole frames and the widget draws the newest one, so it never reads a buffer being written
and never draws a trace mixing two frames. Reading a float array that `process()` writes, without that handoff,
is a data race.

NanoVG basics: `nvgBeginPath`, `nvgMoveTo`, `nvgLineTo`, `nvgRect`, `nvgRoundedRect`, `nvgCircle`,
`nvgFillColor`/`nvgFill`, `nvgStrokeColor`/`nvgStrokeWidth`/`nvgStroke`, `nvgLinearGradient` with `nvgFillPaint`.
For text, load fonts each frame with `APP->window->loadFont(asset::plugin(pluginInstance, "res/font.ttf"))` (Rack
caches them) and check the result before use.

For expensive drawing that changes rarely, put it in a `FramebufferWidget` child and call its `setDirty()` when the
content changes; Rack re-renders it only then.
