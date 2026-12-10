# Component library

Rack's stock knobs, ports, switches, lights and screws are declared in `$RACK_DIR/include/componentlibrary.hpp`
(namespace `rack::componentlibrary`, available through `<rack.hpp>`). Every name below is in the SDK 2.6.6 header;
if a name is not there, it does not exist. Check the header before using one from memory or from an older plugin.

## Knobs

| Family | Classes |
|---|---|
| Round (VCV) | `RoundSmallBlackKnob`, `RoundBlackKnob`, `RoundLargeBlackKnob`, `RoundBigBlackKnob`, `RoundHugeBlackKnob`, `RoundBlackSnapKnob` (snaps) |
| Trimmer | `Trimpot` |
| Davies 1900h | `Davies1900hBlackKnob`, `Davies1900hWhiteKnob`, `Davies1900hRedKnob`, `Davies1900hLargeBlackKnob`, `Davies1900hLargeWhiteKnob`, `Davies1900hLargeRedKnob` (no small size) |
| Rogan | `Rogan1P*`, `Rogan1PS*`, `Rogan2P*`, `Rogan2PS*`, `Rogan3P*`, `Rogan3PS*` in `Blue`, `Green`, `Red`, `White` (for example `Rogan2PWhite`, `Rogan1PSRed`); also `Rogan2SGray`, `Rogan5PSGray`, `Rogan6PSWhite` |
| Others | `SynthTechAlco`, `BefacoBigKnob`, `BefacoTinyKnob` |

A knob snaps to integers when its widget sets `snap = true` (as `RoundBlackSnapKnob` does) or its `ParamQuantity` has
`snapEnabled` (set by `configSwitch`, or `getParamQuantity(id)->snapEnabled = true`).

## Sliders

`VCVSlider`; with a light, `VCVLightSlider<TLight>` (for example `VCVLightSlider<YellowLight>`, placed with
`createLightParam*`); `BefacoSlidePot`. `LEDSlider`, `LEDLightSlider` and `LEDSliderGreen` and its colour siblings
are older names kept for compatibility.

## Ports

`PJ301MPort`, `DarkPJ301MPort`, `ThemedPJ301MPort` (follows the light/dark panel setting), `PJ3410Port`,
`CL1362Port`.

## Switches and buttons

| Kind | Classes |
|---|---|
| Toggles | `CKSS` (2 positions), `CKSSThree`, `CKSSThreeHorizontal` (3), `NKK` (3), `BefacoSwitch` (3) |
| Momentary | `VCVButton`, `TL1105`, `CKD6`, `PB61303`, `BefacoPush`, and `MomentarySwitch<TSwitch>` to make any switch momentary |
| Latching | `VCVLatch`, `VCVBezelLatch` |
| With a light | `VCVLightButton<TLight>`, `VCVLightLatch<TLight>`, `VCVLightBezel<TLight>`, `VCVLightBezelLatch<TLight>`, placed with `createLightParam*` |
| Bezel | `VCVBezel` |

`LEDButton`, `LEDBezel`, `LEDLightButton` and `LEDLightBezel` are older aliases of the `VCV` names.

## Lights

A light is a size template around a colour: `TinyLight`, `SmallLight`, `MediumLight`, `LargeLight`, or the flat
`TinySimpleLight` to `LargeSimpleLight`, around `WhiteLight`, `RedLight`, `GreenLight`, `BlueLight`,
`YellowLight`, `GreenRedLight` or `RedGreenBlueLight`. Example: `MediumLight<GreenLight>`.

A light with several colours uses one light ID per colour, consecutive from its first ID: `GreenRedLight` uses 2,
`RedGreenBlueLight` 3. Leave room in the `LightId` enum (`ACTIVE_LIGHT, CLIP_LIGHT = ACTIVE_LIGHT + 2`).
`RectangleLight<TBase>` makes any light rectangular.

## Screws and misc

`ScrewSilver`, `ScrewBlack`, `ThemedScrew`; `SegmentDisplay`. Panel connectors used by the audio and MIDI
modules: `AudioButton_ADAT`, `AudioButton_USB_B`, `MidiButton_MIDI_DIN`.

## Example

This compiles against SDK 2.6.6 (checked with `-fsyntax-only`; not run):

<!-- harness: tests/snippets.cpp#components -->
```cpp
struct PanelExample : Module {
	enum ParamId { FREQ_PARAM, FINE_PARAM, MODE_PARAM, RANGE_PARAM, SYNC_PARAM, LEVEL_PARAM, PARAMS_LEN };
	enum InputId { PITCH_INPUT, INPUTS_LEN };
	enum OutputId { OUT_OUTPUT, OUTPUTS_LEN };
	enum LightId { SYNC_LIGHT, LEVEL_LIGHT, ACTIVE_LIGHT, CLIP_LIGHT = ACTIVE_LIGHT + 2, LIGHTS_LEN };  // GreenRedLight uses 2 IDs
	PanelExample() {
		config(PARAMS_LEN, INPUTS_LEN, OUTPUTS_LEN, LIGHTS_LEN);
		configParam(FREQ_PARAM, -4.f, 4.f, 0.f, "Frequency", " oct");
		configParam(FINE_PARAM, -1.f, 1.f, 0.f, "Fine");
		configSwitch(MODE_PARAM, 0.f, 2.f, 0.f, "Mode", {"Sine", "Triangle", "Saw"});
		configSwitch(RANGE_PARAM, 0.f, 1.f, 1.f, "Range", {"Low", "Audio"});
		configButton(SYNC_PARAM, "Sync");
		configParam(LEVEL_PARAM, 0.f, 1.f, 0.8f, "Level", "%", 0.f, 100.f);
	}
};

struct PanelExampleWidget : ModuleWidget {
	PanelExampleWidget(PanelExample* module) {
		setModule(module);
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, 0)));
		addChild(createWidget<ThemedScrew>(Vec(RACK_GRID_WIDTH, RACK_GRID_HEIGHT - RACK_GRID_WIDTH)));
		addParam(createParamCentered<RoundLargeBlackKnob>(mm2px(Vec(15.24, 20.0)), module, PanelExample::FREQ_PARAM));
		addParam(createParamCentered<Trimpot>(mm2px(Vec(7.62, 34.0)), module, PanelExample::FINE_PARAM));
		addParam(createParamCentered<RoundBlackSnapKnob>(mm2px(Vec(22.86, 34.0)), module, PanelExample::MODE_PARAM));
		addParam(createParamCentered<CKSS>(mm2px(Vec(7.62, 48.0)), module, PanelExample::RANGE_PARAM));
		// A button with a light inside: one param ID and one light ID.
		addParam(createLightParamCentered<VCVLightBezel<WhiteLight>>(mm2px(Vec(22.86, 48.0)), module,
			PanelExample::SYNC_PARAM, PanelExample::SYNC_LIGHT));
		addParam(createLightParamCentered<VCVLightSlider<YellowLight>>(mm2px(Vec(15.24, 70.0)), module,
			PanelExample::LEVEL_PARAM, PanelExample::LEVEL_LIGHT));
		addChild(createLightCentered<SmallLight<GreenRedLight>>(mm2px(Vec(25.0, 90.0)), module, PanelExample::ACTIVE_LIGHT));
		addChild(createLightCentered<MediumLight<RedLight>>(mm2px(Vec(5.5, 90.0)), module, PanelExample::CLIP_LIGHT));
		addInput(createInputCentered<ThemedPJ301MPort>(mm2px(Vec(7.62, 108.0)), module, PanelExample::PITCH_INPUT));
		addOutput(createOutputCentered<ThemedPJ301MPort>(mm2px(Vec(22.86, 108.0)), module, PanelExample::OUT_OUTPUT));
	}
};
```

Positions are in millimetres from the panel's top-left corner, converted by `mm2px()`
([panel-design.md](panel-design.md#placing-components-with-mm2px)). To make a component of your own, subclass
`app::SvgKnob`, `app::SvgSlider`, `app::SvgSwitch` or `app::SvgPort` and load frames with
`Svg::load(asset::plugin(pluginInstance, "res/....svg"))`, following the classes in the header.
