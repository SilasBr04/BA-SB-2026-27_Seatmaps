# Recording Guide

**Status:** Draft v0.3 (Proposed), 1 Dec 2026. Based on the first pilot video
(`data/raw/pilot/test.mp4`, latest run `runs/test_2026-11-03_1653`; the video was recorded
before this guide existed and does not follow all of it, e.g. 720p). v0.2 after a review on
3 Nov. v0.3 with the findings of the first office pilot video (`data/raw/pilot/room1.mp4`,
run `runs/4.02_2026-12-01_1639`: 24.8 s, 720p, portrait), and landscape proposed instead of
portrait (1 Dec). Rules marked *(unverified)* have no observed basis yet and are checked on the pilot
video of a real office room. Settle the points under "Open" before the evaluation recordings.

For the person filming one office room with a smartphone. One video = one room.

## Before recording

- **The room must be empty of people.** If someone walks in, stop and record again later.
- **Persons in reflections or behind glass count as persons in the video.** Cover mirrors.
  Watch out for glass doors, glass walls and windows to a corridor: nobody may walk past while
  recording. In the pilot video, the person filming was visible in a wall mirror.
- **Do not move any furniture.** Leave desks, chairs and screens where they normally are; do
  not turn screens away or push chairs under desks. The pipeline uses chairs and screens to
  find seats and their orientation, and the map has to show the room as it is used.
- Switch on the room lights and open the blinds, so the image is bright (less motion blur).
- Phone camera: main (1x) lens, **1080p, 30 fps** *(unverified)*. No slow motion, no
  wide-angle lens, no zoom, no filters, no HDR video *(unverified)*. Higher resolutions bring
  no benefit: frames are reduced to at most 1280 px width.
- Switch off strong stabilization modes (e.g. "Action mode") and automatic macro/lens
  switching *(unverified)*: both change the image during the video, which may disturb the
  camera motion reconstruction.
- Wipe the lens.

## Recording

- **Duration: at least 60 seconds.** The pipeline uses up to 40 keyframes and takes at most
  one per 1.5 s, so shorter videos give fewer keyframes (the 28 s pilot video gave 18 keyframe
  windows, of which 17 got a keyframe; the 25 s office pilot video gave 16). For a room with
  8 desks, plan on rather more than 60 s.
- **Walk slowly and turn slowly.** Fast turns smear the image; those frames are dropped. In the
  pilot video, about a quarter of the frames were dropped, almost all of them during turns.
  Speed also matters when the image stays sharp: the pipeline looks at 3 frames per second,
  and in the office pilot video objects moved so far between them that the same chair or
  screen got up to three different track IDs.
  Rule of thumb *(unverified)*: one full turn of the camera should take at least 10 seconds.
- **Keep moving steadily.** Standing still yields near-identical frames that add no information.
- Walk **once along the walls of the room**, camera pointing roughly towards the middle of the
  room, slightly downwards so desks and the floor are in view.
- **Every desk must be fully in view at least once**, ideally from two different directions.
  Desks hidden behind others: walk into the aisle between them. In the pilot video the desks
  were barely ever fully in view, and the detector found almost none of them (stage 2, 23 Nov).
- **The same for every chair and screen:** each one fully in view at least once, not only cut
  off at the image edge or hidden behind a desk. In the office pilot video (1 Dec) some chairs
  were only ever partly in view; no detector can find an object that is never shown. It does
  not matter in which frame: stage 2 looks at every kept frame, not only the keyframes.
- **Every wall and corner of the room must be in view at least once**, so the room shape can
  be derived. Show walls and corners together with furniture where possible and do not hold
  the camera close to a blank wall: in the office pilot video 4 of 16 keyframes showed only a
  wall, a door or a calendar, and those frames contain nothing to detect.
- **Hold the phone in landscape (horizontally)** *(proposed 1 Dec, to be checked with the next
  recording)*. Office rooms are wider than high, so a landscape frame shows more desks side by
  side, and fewer objects are cut off at the left and right edge (in the portrait office pilot
  video some chairs were never fully in view). Stage 3 also needs it: VGGT scales every frame
  to 518 px width and, in its default mode, cuts off the top and bottom of taller frames; a
  portrait frame loses about 44 % of its height there, a landscape frame nothing.
- Hold the phone at chest height. **Do not rotate the phone** during the video and do not roll
  it sideways; pointing it slightly downwards is fine, so desks and floor stay in view (a
  landscape frame shows less floor and ceiling than a portrait one).
- Start and end at the door.

## After recording

- Watch the video once: no persons (also not in reflections or behind glass), every desk and
  every corner visible, no long blurry stretches.
- Name the file after the room (e.g. `4.02.mp4`) and hand it to the operator.

## For the operator

- Copy the video to `data/raw/pilot/` or `data/raw/evaluation/`. Videos are never committed
  (`data/` and video files are excluded by `.gitignore`).

## Open

- **Portrait or landscape?** Proposed 1 Dec: landscape (see "Recording"). Confirm with the next
  office recording: are more objects fully in view, and are desks still detected as well?
- **Time measurement for H1** (evaluation recordings only): recording time counts towards the
  editing time of the semi-automated path. Define when the clock starts and stops (with or
  without preparation such as lights, blinds and covering mirrors) and whether re-recordings
  are counted.
- **Screens on or off?** Switched-on screens may show personal or confidential content;
  whether screens are detected better on or off is checked in the stage 2 spike.
- **Exact walking path** for large rooms with several desk blocks: is walking into the aisles
  only where desks are hidden enough, or should the path always go through every aisle?
- **Viewing height and distance:** in the office pilot video the desks were seen mostly from
  the side at chest height, and the pretrained detector found 1 of 8 desks. Whether filming each
  desk row from further back or from higher up helps is checked once the detector has a desk
  class (stage 2, YOLOE test).
- **Cluttered desks:** in the pilot video the desks were covered with many items, which may
  be one reason they were hardly detected. Clearing desks conflicts with "do not move
  anything" and with recording rooms as they are used; decide after a test with a video that
  shows the desks in full.
- Check the rules marked *(unverified)* and the duration and speed rules with a pilot video of
  a real office room.
