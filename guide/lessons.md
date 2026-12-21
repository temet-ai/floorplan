# Lessons from the first house

Rules from building the first house from its drawings, August to December 2026, and putting it on its owner's Home Assistant. Each says what to do and why; most also say what happened when it was not done, and the rest are reasoned from the work without a failure behind them yet. The steps already follow them. Read this page before changing one of the tools, or when a house needs something the tools do not cover yet.

## Reading the drawings

- **Read sizes from the PDF's vectors.** The first model was measured off 150 dpi pictures of the sheets, and its owner corrected it 36 times in August, mostly for misread drawings and parts that were never drawn (the stairs 9 times, the site and fences 8). Reading the PDFs with `drawing.py` got every flight, landing and turn of the garage stair right on the first try.
- **When a reading clashes with anything, read the drawing again on every sheet that draws the thing before calling it a difference.** The owner: "The drawings and architectural plans were correct. claude kept interpreting them incorrectly." Every "discrepancy between sheets" written down in August turned out to be a misreading or an earlier design.
- **Never measure the drawing against the model.** A registration or a level anchored on a wall of the model carries the model's error into everything measured from it. Anchor on the sheet's own features: a corner, a level line, a boundary peg.
- **Measure drawn lines, not label text.** `3,8m` on a bedroom was its depth. A row of August's list of faults to fix blamed the council plan's 16 225 mm chain for the living wing; the chain was right.
- **Calibrate on spans between two faces.** A single wall face matched to the other face of the same wall passes every spot check and is out by the wall's thickness.
- **Know which layer a line is on.** A dimension line, a furniture outline, a door swing and a wall look alike in a picture. In the PDF the pen's width tells them apart: walls were drawn at 0.9 on the example, dimension lines at 0.3.
- **Follow the highest status, then the latest date, and the owner's word over all** ([the rule](03-collect.md#which-drawing-counts)). An outside wall stood where the later electrical CONSTRUCTION sheet drew it, 33 cm from where the tender plan had it.

## Building the model

- **Write every change to the model into its build script, the same day.** Unsaved live work was lost twice in August, and a crash recovery that ran the build stages again brought back the objects the owner had deleted by hand.
- **Keep what the owner did by hand.** The owner moves furniture, deletes what is wrong and adds what is missing in Blender. `save.py` carries all three into every rebuild; anything else that writes the owner's file loses them.
- **Build only what a source shows.** Every invented part (a pergola at the back, windows where there were none, a kerb, a fence) had to be found and taken out later. Where nothing shows a thing that must be there, build it and mark it as a guess: pipes on no drawing are dashed.
- **Build the house as it stands.** A gym and studio that were drawn and never built stood in the model until the owner said so; designs that were not built go in a folder of their own.
- **Moving a block of the house, check every object, not a few.** After the living wing moved 1.83 m, spot checks passed while four things were wrong: a retaining wall whose span had turned inside out (the box helper sorted its corners and made it a small plausible box), a planter stretched and floating, a door left without its wall, and a 4.1 m cliff in the ground. Compare every object against a rebuild made before the move.
- **One object per thing, named for what it is.** Codes like `T-01` mean nothing to a person. The pictures, the checks and the dashboard all find things by name and collection.
- **Put the house's facts into the parts.** The first house's windows are all double glazed, with a fixed post between two panes; once that went into the window part of its kit, every new building drawn from that kit had it.
- **A flat-looking material: compare its feature size with a pixel.** A gravel texture of 26 mm stones rendered at 60 mm a pixel averages to grey however its node tree is changed. Find which object and material fill the disputed pixels with a ray cast from the camera before touching a shader, and render a second view as a control.
- **In Blender's Mix node set to colour, `inputs['A']` is the number socket.** The colour path keeps its default without an error. Pick the socket by type.
- **One session changes a shared Blender at a time.** In August two workers changed the owner's live Blender together, and one's changes crossed the other's messages; the run was redone one block at a time, with one worker applying changes.
- **Call a function directly when sending code through the Blender MCP server.** Each call runs in a fresh namespace, and a script guarded by `if __name__ == "__main__"` does nothing there.
- **A test Blender gets its own config folder.** One test copy went to the top of the owner's recent files, and the owner worked in it instead of the house.

## Checking

- **Look and count before solving cameras.** Most of what was wrong with the first house (31 differences from one walk-round) was found by watching the clip and counting steps, panes and posts.
- **Take a difference the video shows to the owner before moving a wall.** A difference goes to the owner with the sheet and the time in the clip; walls move on the owner's yes.
- **Have the pictures judged by someone who did not make them.** An agent given only the frames and the render, with no numbers or claims, found the path too long, the planter boxes too tall and the bushes broad-leaved, in a part of the garden already placed from the video.
- **Keep checks in proportion.** One check after a large change, not a sweep of every pose on every render: "we're just prototyping, not running a test suite".
- **Show the owner the real frame and the model from the same spot**, and say which parts are new and which old before the owner looks.

## The dashboard's pictures

- **Never move the dashboard's camera.** Every layer, mask and point is laid on the others and on pictures drawn earlier. Check that new layers land on old ones (the first house's set was checked by matching edges, part by part).
- **A new camera needs `view_layer.update()`.** Without it, it stands in the middle of the world, and anything worked out from it lands in the wrong place: the focus band of the tilt-shift fell across the garage and the gate, which went blurred.
- **Add lamps to the night as light, before the tone curve.** Draw each zone alone in the dark, add it to dusk while both are linear, and solve for the layer that gives that result when screened. Better still, keep everything linear and mix it in a shader with the tone curve as a 33 x 33 x 33 table, as the first house's weather layer does.
- **For the lamp layers, put back what was cut off, hidden from the camera.** With the roof off, a lamp lit the neighbouring rooms.
- **Leave what always glows out of the lamp layers.** A screen and a growing tent showed up in every lamp's layer until they were switched off for those pictures; they belong in the base pictures (the first house's weather layer gives them one picture of their own).
- **Give the cut faces a flat colour that only the camera sees, and change it with the daylight.** In an ordinary material they light the rooms, and at dusk they glow.
- **Make dusk light enough to find every room with every lamp off.** The first dusk was "very dark"; it went up about 1.5 stops.
- **A mask in a bed in paving needs the height of the paving and the soil together**, with holes filled from the neighbours. The masks of a climber in a patio bed went missing.
- **Snap the owner's marks to what they plainly mean, and keep both.** A tap on a slanted picture is a hand's width off.
- **Draw a room over other rooms in its place, and lift it off with a patch.** Rooms drawn 2.15 times larger in the corners of the picture confused the owner.
- **A storey's patch covers its shadow too.** Masked only where the storey stood, its shadow stays on the rooms beside it as a hard edge when the patch fades in. Mask by where the two finished pictures differ.
- **For a weather overlay, draw the sky and the sun apart.** A sun drawn into the base gives two suns once the overlay adds its own. The first house's weather draws the sun every half hour for five times of the year, 7 degrees wide so two neighbouring suns blend without a double shadow.
- **Work out where north is on the screen before drawing wind.** The first house's wind blew the wrong way for a day. `build_map.py` prints the compass bearing the camera looks towards.
- **Let rain land only where the sky is overhead, and lay fog mostly over plants and grass.** The first house's rain uses a height map of the house from above with its roof on, widened so an awning's slats keep the ground under them dry; fog kept off the paving leaves the doors and the gate readable. An independent reviewer given only the stills found fog over the gate, flat sheets of rain and white puddles before that.
- **Match a live night to the approved still by measuring it.** Compare the lightness of the lawn, the drive and a wall in both, not by eye.
- **Write a set's manifest only after every file in it is made, and treat a missing picture as dark.** A half-made set must never stop the whole effect.
- **Draw wet ground's reflections from one height per point.** At this angle the reflection of anything lies straight above it on the screen, so a map of how far up the reflected thing stands, per point, is enough.
- **Clean up the noise on the graphics card too** (`denoising_use_gpu`). On the processor it took four times as long as drawing the picture.
- **On an 8 GB graphics card, run one big drawing job at a time.** A film and the house open in Blender at once filled the card and the machine went down; the film now gives way below 1200 MiB free.

## Working on the files

- **Commit a new script before the first scripted edit to it.** A replace that matched an earlier loop wiped 80 lines of a file that was in no git; it came back only from the session's transcript. A scripted edit checks how often its text occurs first.
- **A check against a worktree that others change is void if the files changed under it.** Note the commit and the file times before a probe and after.

## The owner's pages

- **Measure a tap from the picture itself.** The first marking page measured from the box round the picture; once the zoom buttons pushed the picture down, every mark landed up to about 100 px high. Keep the picture and what is drawn over it in one cell, with nothing able to push one away from the other.
- **The owner's file is never written over.** The garden map saves the owner's work with the save before it kept beside it; every other tool reads it and none writes it.
- **A page on claude.ai keeps its data in one account and did not work on the owner's phone.** The first house's marks moved into a card of its dashboard. floorplan's marking page and garden map are small local servers instead; the marking page opens on a phone on the same Wi-Fi with `--lan`.

## Home Assistant

- **Check every entity before deploying.** In the owner's earlier dashboards, entity ids that looked right and were not (`sensor.enviro_*` for `sensor.enviro_sensor_*`) were the largest group of more than 40 failures.
- **Keep what was there before a deploy**, so a broken dashboard can be put back.
- **Give a changed file a new address.** A `?v=` on the card's resource and on every picture, or phones keep the old one.
- **On a phone, show nothing until asked.** Every icon at once was "quite busy with no way to hide items".
- **Cameras that stream on demand are started when their sheet opens, stopped when it closes, with a time limit; a battery camera is never woken by the card.** Live video in the browser needs the go2rtc add-on.
- **Weather integrations change terms.** AccuWeather began to charge and was replaced; a weather entity written in the old `platform: template` form raised a configuration error and had to be written in the new form.
- **Test touch on a phone with real touch input.** Pinch-zoom on the first house took six releases: the first fixes were tested with made-up pointer events, which never left a finger behind. A lifted finger the browser never reports, a finger that moves before the second lands, and the last movement as fingers lift each moved the view. Test with `Input.dispatchTouchEvent` through the DevTools protocol, fingers lifting in different orders, and check the card's version in the console first.
- **Look at a sensor's history before building on it.** The alarm's indoor motion sensors recorded no movement in a whole day of history, so the movement trail stayed dark indoors.
- **Keep the registered card resources to what the dashboards use.** Every one loads on every dashboard: 66 of them took a slow phone 23.7 s to show the tiles, and 12.8 s once the unused ones were unregistered.
- **Use a long-lived token, on the Home Assistant machine too.** Inside the SSH add-on, its own `SUPERVISOR_TOKEN` got 401 from the API.
- **Read Home Assistant's log over ssh.** `/api/error_log` returns nothing on current versions; `ha core logs` does.
- **After taking a device or service out of Home Assistant, run the entity check on every dashboard.** Removing the weather service left a weather entity and four sensors missing on two other dashboards.
- **Poll a provider that charges per call slowly.** Conditions every 30 minutes and the forecast every 6 hours came to about 1,600 calls a month.
- **One agent changes the card and the dashboard at a time.** An agent on the Home Assistant machine owned the first house's card; changes from elsewhere went to it as briefs.
