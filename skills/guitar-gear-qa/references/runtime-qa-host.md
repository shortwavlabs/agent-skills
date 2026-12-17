# Runtime QA: host and backend gate

Part of [runtime QA](runtime-qa.md). Read at phase D, when the editor is tested in the plug-in and its hosts.

## Host and backend gate

Use `juce-plugin`'s Three.js/WebView UI reference for implementation. Test the production embedded frontend with the dev server stopped and networking unavailable, including all images, GLB, camera data, fonts and optional decoders. Browser Chrome success does not prove native WebKit or Windows WebView2 success. Record each OS/backend/version separately; unavailable platforms are NOT CHECKED.

Verify accessible control acceptance (the accessible physical controls section of `juce-plugin`'s Three.js interaction reference) using keyboard and assistive technology on each supported backend.

For each important control: 3D interaction → host value/recorded automation → playback → matching visual state. Verify begin/end gestures for every ending (the `gestures` section of that report); orbit must resume. Test all nine knobs when the asset has nine, otherwise the actual product's complete control list.

Save and restore all discrete choices through editor close/reopen, fresh plugin state restore and DAW save/quit/reopen. APVTS must win over frontend defaults. Check every product-defined pose and all derived lamps/mechanisms together; for an `inputMode` choice, verify each jack selection, plug placement and the DSP-facing flag. Do not infer audio behavior from a switch's artwork or physical pose.

Test the actual clean embedded build, not only the dev server. After a known visible frontend change, rebuild from the native target and prove the packaged editor changed; otherwise compare the packaged asset list/hashes with the expected `dist` outputs before visual sign-off. Then test an instance ladder (such as 1, 2, 4, 8, up to the largest count the product expects). Measure audio cost separately from editor cost: the audio callback with the editor closed and open, and the CPU of the host main thread and of the WebView's helper processes, which a host's own performance meter may not include (method and tooling: `juce-plugin`'s performance investigation reference). Measure editor open/GLB load time, visible and hidden CPU, idle GPU behavior, memory growth and repeated editor-close resource cleanup. Test instance isolation by changing one instance. Distinguish one visible editor from all editors visible, DAW-wide RSS from per-instance memory, and geometry counts from renderer draw calls. Record unsupported instrumentation honestly. Use pluginval/auval and existing knob automation/state checks where available; they complement visual/backend checks.
