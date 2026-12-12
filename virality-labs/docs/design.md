# Studio design notes

The central object is one unpublished cut. Analysis, Simulation and Compare stay in the same window. The file name stays visible on larger screens, the next relevant action sits beneath the inspector and the paper opens without losing the current experiment.

## What the Mobbin references changed

I inspected these web previews and one upload flow through the Mobbin plugin. The references informed interaction and layout. The product uses original graphics and code.

| Problem | Observed pattern | Studio decision |
| --- | --- | --- |
| First upload | The [Patreon flow](https://mobbin.com/flows/225df12d-79f1-40bc-9a4d-c8d04503aa8d?tab=screens&utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) shows the upload area becoming the actual video beside publishing options. | Keep context fields out of the first screen. Show a playable file, fields and a single analysis action together after selection. |
| Creative workspace | [Figma](https://mobbin.com/screens/495a4d06-deb9-4396-8970-c10a32de116d?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) has a central canvas, property inspector and horizontal time axis. [VEED](https://mobbin.com/screens/49c09195-d485-4125-8ef2-acd8e813ba9a?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) keeps playback and the filmstrip close. | Keep the video and time controls in one continuous surface. Put context and evidence on the right. |
| Audio, language and movement | [Riverside](https://mobbin.com/screens/d9ca5869-d1a3-43d4-b174-3af6d6baa1c5?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) puts the transcript beside the preview and a waveform below. | Put extracted speech and visible text in expandable rows. Show sampled keyframes and a separate, time-proportional motion track below the preview. Frame clicks seek to the sample timestamp. |
| Network and scientific inspection | The [Tines access map](https://mobbin.com/screens/0a9d6c29-3cc5-4c2f-8a19-09b9e8fe341c?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) uses grouped nodes and faint links on a broad canvas. A [GitHub network graph](https://mobbin.com/screens/d3dd63b0-73bc-4b5b-98b6-c3f21e508c40?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) labels the time dimension explicitly. These are structural references from other domains. | Group agents by response style. Give active social paths stronger contrast, keep time on a separate scrubber and expose the actual log behind a point. |
| Interactive simulations | [ElevenLabs](https://mobbin.com/screens/e57e8ab1-9b79-4c5f-9612-f64f22c27193?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) places simulation test parameters beside its output. | Keep population and seed visible before starting, then lock those values for a paired revision. The timeline replays recorded states. |
| Agent progress | [GitHub](https://mobbin.com/screens/f621ecbc-de97-4a84-b0e0-0ca92fc3fdc3?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) shows the active task, elapsed context and in-progress work together. | Keep the server job state, session identifier and returned detail next to the studied video. Separate new authorized work, replay and local rendering. |
| Version comparison | [Air](https://mobbin.com/screens/15c3d832-60d9-4e8d-a5d7-fbf454b17be6?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) labels versions above a shared comparison area and exposes side-by-side mode. | Give both cuts equal space. Allow paired playback and independent controls, display signed changes beside both raw values and expose the edit manifest. |
| Evidence exploration | [Dovetail](https://mobbin.com/screens/53cb7b5c-1102-43af-9599-47486103555f?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) separates evidence from ideas and attributes each item. | Keep observations in the Oriane tab, link applicable recommendations to individual posts and expose a second topic-filtered report library. |
| Analytics | [Braintrust](https://mobbin.com/screens/ce2fb250-869f-4862-94da-53adb76f1f43?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) puts numerical summaries near its plots and links to underlying traces. The reference is from developer analytics. | Keep reach, watches, shares and social exposures in one row. Give each segment the same rate scale and make the full event trace downloadable. |
| Synchronized review | [Frame.io on Mobbin](https://mobbin.com/screens/47e3ef66-fad0-4e83-95b6-5f4653967a80?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) shows a common timeline below two previews. | Both cuts share transport and scrubbing. An optional frame offset comes from the verified single-trim manifest. One audio channel plays at a time. |
| Confirming a paid action | [Superhuman Docs on Mobbin](https://mobbin.com/screens/ac9c34b1-de34-494a-aa90-bbeaa76970d4?utm_source=chatgpt&utm_medium=ai-assistant&utm_source_platform=mcp) summarizes a commitment before confirmation. | Show the input, proposed duration, cut boundaries, data transfer and credit cap before a Cloud session. |

Search did not surface a verifiable Tamara screen. No Tamara design endorsement is implied. The client handoff was tested independently at desktop, 390 and 320 pixels.

## Reading the interface

- The orange segmented V is in `web/public/mark.svg`. Inter and IBM Plex Mono are bundled locally. The point surface on the upload screen is brand artwork.
- The simulation draws every viewer from the initial server packet. The layout is a seeded arrangement inside five synthetic viewing styles. Distance within a cluster carries no quantitative meaning.
- A dot shows the viewer's latest action. Cluster counts show distinct reached viewers. Gray edges sample directed peer connections. Orange edges trace social exposures and fade with elapsed ticks. Animated particles sample arrivals. Selecting a viewer highlights its supplied peer and recorded exposure paths.
- Event trace shows a sample. Memory and conditional probabilities appear only for a sampled latest event. The downloaded trace includes all recorded exposures. Each tick represents 30 simulated minutes.
- A matched comparison fixes seed and population. Watch and share rates divide by all exposures. These outcomes depend on the simulator's assumptions.
- Desktop uses two columns with a scrollable inspector. Narrow screens stack the media, actions and detail. Reduced-motion preferences stop the cover animation and moving graph particles.

## Browser checks

Run from `web` with dependencies installed, the studio on port 8766 and Chrome available.

```sh
npm run build
node tests/studio.mjs
POPULATION=100000 node tests/upload.mjs
```

The first script uses the bundled sample and a recorded Devin edit when available, falling back to a local render. It opens the remote consent screen without approving it. The second uploads the sample as a new file and checks local rendering. It requires report mode to avoid paid lookups. Set `CAPTURES` to a scratch directory for screenshots. These tests create local assets and run logs.
