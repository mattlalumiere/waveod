# Feature Specification: Backing track, play along with a song without the parts you choose

**Feature Branch**: `backing-track`

**Created**: 2026-12-29

**Status**: Draft

**Input**: "I want to build a way to integrate a Music Track Removal Tool with local Ai model. However, I need to
understand if there's a way to send data back to the pedal and have it play it without effects."

The pedal can already do its part: sound the computer plays on USB playback channels 1 and 2 joins the outputs after
the effects, the looper, the output EQ and the drums (`src/engine/audio_engine.c`). No firmware change is needed. This
is a Studio feature.

## User Scenarios & Testing

### User Story 1 - Play a song through the pedal (Priority: P1)

A guitarist opens a song file in Studio and plays it through the pedal's outputs, unchanged by the effects, while
playing their own guitar with the preset they like.

**Why this priority**: It is useful alone (many people have backing tracks made without guitar), it needs no model,
and every other story plays through it.

**Independent Test**: With no separation tool installed, open a song, press play, and change presets while it plays.

**Acceptance Scenarios**:

1. **Given** a connected pedal and a song file, **When** the person presses play, **Then** the song is heard in stereo
   from the pedal's outputs and the guitar is heard with its effects.
2. **Given** a song playing, **When** the person changes preset or turns a block on or off, **Then** the guitar's sound
   changes and the song's does not.
3. **Given** a song playing, **When** the person pauses, moves to another moment or changes the song's level, **Then**
   it happens without changing any setting stored on the pedal.
4. **Given** no pedal, **When** the person presses play, **Then** Studio says that it needs the pedal, and does not play
   from the computer's speakers instead.

---

### User Story 2 - Choose which parts to leave out (Priority: P1)

The person asks Studio to split a song into parts, and chooses which ones to leave out: the guitar, the vocals, the
bass, the drums, or any several of them. They play or sing those themselves.

**Why this priority**: It is the reason for the feature.

**Independent Test**: Split a song, leave out each part in turn and then two together, and compare with the original.

**Acceptance Scenarios**:

1. **Given** the separation tool is installed, **When** the person asks to split a song, **Then** the work runs on this
   computer, shows its progress and can be cancelled, and the rest of Studio and the pedal stay usable.
2. **Given** a song that has been split, **Then** its parts are listed by name (vocals, drums, bass, guitar and the
   others the model gives), each with a switch to leave it out, a solo and a level.
3. **Given** a song playing, **When** one or more parts are left out, brought back or changed in level, **Then** it is
   heard at once, without a click and without the parts losing time with each other.
4. **Given** a song split before, **When** it is opened again, **Then** its parts, their levels and the ones left out
   are as they were, without splitting it again.
5. **Given** a model that does not give a part the person may want (the guitar, for example), **Then** Studio lists the
   parts it gives before splitting, and names the one that instrument will be in.
6. **Given** a song just split, **Then** nothing is left out until the person chooses, and leaving every part out is
   shown as silence, not as an error.

---

### User Story 3 - Install the separation tool (Priority: P1)

Someone who has never installed a model gets it working from Studio, knowing what they are downloading.

**Why this priority**: Story 2 cannot be used without it. It follows the guided setup of spec 007.

**Independent Test**: On a computer without the tool, go through the setup to the end with only what the screen says.

**Acceptance Scenarios**:

1. **Given** the tool is not installed, **When** the person asks to split a song, **Then** Studio offers to install it,
   and says from where, how large it is, the disk space it needs and the model's terms of use.
2. **Given** the person does not confirm, **Then** nothing is downloaded, and story 1 works as before.
3. **Given** a download that stops, **When** it is started again, **Then** it goes on from where it was.
4. **Given** a computer that cannot run it, **Then** Studio says what is missing before any download.
5. **When** the person removes the tool, **Then** only what Studio installed is deleted, after asking about the songs
   already split.
6. **Given** a model with unclear or non-commercial terms, **When** the person has not accepted the notice, **Then** its
   download cannot start.

---

### User Story 4 - Practise one passage (Priority: P2)

The person marks the start and the end of a solo and repeats it.

**Why this priority**: It makes the tool good for learning, but playing the whole song already has value.

**Independent Test**: Mark a passage of 10 seconds and let it repeat for 5 minutes.

**Acceptance Scenarios**:

1. **Given** a song, **When** the person marks a passage, **Then** it repeats with no gap or click where it starts over.
2. **Given** a marked passage, **When** the song is opened on another day, **Then** the passage is still marked.

---

### User Story 5 - Use parts I already have (Priority: P3)

The person already has the parts of a song as separate files, from another tool or a multitrack, and loads them.

**Why this priority**: It avoids the installation for some people, and gives a way to use a better model than ours.

**Independent Test**: With no separation tool installed, load four files of the same song and leave one out.

**Acceptance Scenarios**:

1. **Given** several files of the same length, **When** they are opened together, **Then** they are one song with one
   part per file, named after the files.
2. **Given** files of different lengths, **Then** Studio says which ones differ and asks before going on.

---

### User Story 6 - Work from an overlay, on any screen (Priority: P1)

The person is editing a preset. They open the backing track overlay from the status bar, load or pick a song, leave
out the parts they want and press play, without leaving the preset.

**Why this priority**: The song is there to be played against while the sound is being worked on.

**Independent Test**: From each of Studio's screens, open the overlay, load a song, leave out a part, play and close.

**Acceptance Scenarios**:

1. **Given** any screen, **When** the person opens the overlay, **Then** it shows over that screen and closing it
   returns to the same place.
2. **Given** the overlay, **Then** a song can be chosen with a file button or by dropping a file on it, or picked from
   the songs already loaded.
3. **Given** a picked song, **Then** its parts, the switches that leave them out, the play controls and the passage are
   all in the overlay, and so is splitting it.
4. **Given** a song playing, **When** the overlay is closed, **Then** the song goes on, and the status bar shows that it
   is playing and can stop it.

---

### User Story 7 - Use it from another program (Priority: P2)

Someone writes a script, or uses their own assistant app, that loads a song, leaves out parts and plays it.

**Why this priority**: The overlay covers the everyday use. This makes the same actions available to others.

**Independent Test**: With access turned on, a short program loads a file, leaves out one part and plays it.

**Acceptance Scenarios**:

1. **Given** access for other programs is off (the default), **When** one tries, **Then** nothing answers it.
2. **Given** it is on, **When** a program lists songs, loads a file, leaves out parts, plays or stops, **Then** it
   happens as from the overlay, and the overlay shows it.
3. **Given** a program asks to delete songs or to install or remove the separation tool, **Then** it is refused.

---

### Edge Cases

- A file that is not sound, is protected against copying, or cannot be read: a clear message, and nothing is stored.
- A song in mono, at another sample rate, or above the length limit: converted, or refused with the limit stated.
- The pedal is unplugged, restarted, updated or put to sleep while a song plays: it stops, Studio says why, and the
  song stays where it was. It never starts again by itself.
- Re-amping or `Level volumes` is asked for while a song plays, or the reverse: one runs at a time, and Studio says
  which one it stopped.
- Another program is using the pedal's sound: a message that says so.
- The parts added together are too loud: the level is held below distortion for all of them together, so that the
  balance does not change.
- The disk fills up, the computer sleeps or Studio closes while a song is being split: no half-made song is listed,
  and the original file is never touched.
- The original file is moved or deleted after the split: the parts still play.
- Guitar left in the other parts, or other instruments in the guitar's: expected of any model. The screen says that
  the result is an approximation.
- A guitar amplifier connected to the pedal: a whole song sounds dull through it. The screen suggests headphones or
  full-range speakers.

## Requirements

### Functional Requirements

**Playing**

- **FR-001**: The song MUST reach the pedal's outputs after the effects, in stereo, and MUST NOT enter the chain.
- **FR-002**: The person MUST be able to play, pause, move within the song, stop, and set the song's level.
- **FR-003**: Playing a song MUST NOT write to the pedal or change any of its settings.
- **FR-004**: Studio MUST play only to the pedal, never to another device in its place.
- **FR-005**: All the parts of a song MUST stay in time with each other to the sample, for the whole song.
- **FR-006**: A song opened for the first time MUST start 12 dB below full level. A level set for a song MUST be kept
  with it.
- **FR-007**: Backing track, re-amping and level measurement MUST NOT run at the same time. Starting one stops the
  other, and Studio says so.

**Separation**

- **FR-008**: Separation MUST run on this computer. No song, part, name or file location may be sent anywhere.
- **FR-009**: Separation MUST be an optional add-on. Studio MUST start, and stories 1, 4 and 5 MUST work, without it.
- **FR-010**: Nothing may be downloaded or installed before the person confirms, having seen the source, the size, the
  disk space needed and the terms of use.
- **FR-011**: The tool and its models MUST come from a fixed list with their versions pinned, and every downloaded file
  MUST be checked against it, as in spec 007 (FR-002).
- **FR-012**: Studio MUST NOT ship a model's files. The person downloads them from their publisher.
- **FR-012a**: A model whose terms are unclear, or for non-commercial use only, MAY be offered with a notice. The notice
  MUST say so in plain words, link to the publisher's own statement, and be accepted before the download. It MUST stay
  readable afterwards on the tool's page in the overlay.
- **FR-012b**: Studio MUST NOT describe such a model as open or free to use for any purpose, and a model with an open
  licence that gives a guitar part as good MUST be preferred when one exists.
- **FR-013**: Splitting MUST show its progress and be cancellable, and a cancelled or failed one MUST leave nothing
  behind.

**Songs kept**

- **FR-013a**: The person MUST be able to leave out any part, or any several together, and change the choice at any time
  without splitting the song again. No part, the guitar included, is treated as the only one that can be removed.
- **FR-013b**: The parts offered MUST be the ones the model or the files give, not a fixed list.
- **FR-014**: The parts, their levels, the ones left out and the marked passage MUST be kept with the song and open
  again without a new split.
- **FR-015**: The person MUST see how much disk space the songs take and be able to delete one or all of them. The
  original files MUST never be changed or deleted.
- **FR-016**: Songs and parts MUST stay out of the pedal's backups, the logs and the remote control service.

**Overlay and API**

- **FR-020**: The whole flow (load, pick, split, leave out parts, play) MUST be in an overlay that opens from every
  screen. It takes the place of a screen of its own.
- **FR-021**: A song MUST keep playing when the overlay is closed, with its state and a stop control in the status bar.
- **FR-022**: Every action of the overlay MUST be an operation of Studio's API, in its reference (spec 003, FR-001 and
  FR-002). The overlay MUST have no way of its own around it.
- **FR-023**: Other programs MUST be able to list, load, split, set parts, play, seek and stop through that API and a
  small client library shipped with Studio. They MUST NOT be able to delete songs, install or remove the separation
  tool, or accept a model's terms.
- **FR-024**: Access for other programs MUST be off by default and limited to the same computer and user (spec 003,
  FR-007).

**Everywhere**

- **FR-025**: Studio MUST offer demo songs made for waveod, with their parts separate, each downloaded only when the
  person asks and checked before use. Studio's own download carries none of them. Other programs cannot start one.
- **FR-017**: It MUST work the same on Windows and macOS. Where the separation tool cannot run, everything else does.
- **FR-018**: Every text MUST be in the translation catalogue, in all of Studio's languages.
- **FR-019**: Tests MUST run without a pedal, without the tool and without a real song, and never play to a pedal that
  is connected.

### Key Entities

- **Song**: a file the person opened. Its name, length, level, marked passage, and its parts when it has them.
- **Part**: one instrument or group of a song (vocals, drums, bass, guitar, piano, other). Its name, level, and whether
  it is left out or heard alone.
- **Separation tool**: the add-on. Its version, the models installed, the parts each gives, their size and terms.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A person who has a song file hears it through the pedal within 1 minute of opening the overlay.
- **SC-002**: With the tool installed, a 4 minute song is ready to play without the chosen parts in under 8 minutes on a
  computer that Studio says is supported.
- **SC-003**: A song plays for 30 minutes, repeating, with no dropout, and its parts still in time at the end.
- **SC-004**: Changing preset 20 times while a song plays changes nothing in the song's sound.
- **SC-005**: Leaving out a part, or changing its level, is heard in under a quarter of a second.
- **SC-006**: With the network disconnected after the installation, splitting and playing work fully.
- **SC-007**: 8 out of 10 people, on their first try with the tool installed, leave out the part they want without help.
- **SC-008**: Studio's own download grows by less than 1 MB for this feature.

## Clarifications

- 2026-12-29: May Studio offer a model whose terms are unclear or for non-commercial use only? Yes, with a notice: the
  files are never shipped, and the person gets them from the publisher after accepting the terms (FR-012 to FR-012b).
- 2026-12-29: Is it only for removing the guitar? No: the parts to leave out are the person's choice, one or several.

- 2026-12-29: Where is it in Studio? An overlay to load and pick a song and leave out tracks, over any screen, and
  the same actions in the API and SDK. "SDK" is taken to mean a client library for other programs: Studio has none
  today (`src/sdk` is for the pedal's effects).

## Assumptions

- The pedal is connected to the computer by USB, in its `6 in, 4 out` setting. In `2 in, 2 out` Studio cannot connect to
  it at all, as today.
- The pedal's `Computer's sound` setting and MASTER also act on the song. Studio shows this and does not change them.
- Songs are files the person already has. Opening links and streaming services is out of scope.
- It is for a person's own practice. Exporting the parts or a mix is out of scope for the first version.
- Slowing a song down, changing its key, finding its tempo or chords, and recording oneself are out of scope for the
  first version.
- Playing from a phone or from the ESP32 box is out of scope: remote control carries commands, not sound. Play and
  pause from a phone may come later, for a song playing on the computer.
- A song is at most 15 minutes long. The parts of a 5 minute song may take some 300 MB before any compression.
- Playing to the pedal, and finding it among the sound devices, is the work already done for re-amping.

### What is known about the models (2026-12-29)

- Demucs is the first candidate: it runs locally on Windows and macOS. Its original repository is archived, and its
  author maintains a [continuation](https://github.com/adefossez/demucs), at version 4.1.0 of July 2026.
- Its usual model gives four parts (vocals, drums, bass, other), with the guitar in "other". An experimental one adds
  guitar and piano. Its author calls the guitar "okay" and the piano poor.
- Its code is MIT. Its author says that the licence of the model files is not clear, and that the one with guitar
  probably has non-commercial terms (CC BY-NC). Copies elsewhere marked "MIT" do not settle that.
- On a computer without a graphics processor its author gives about 1.5 times the song's length. Not measured here.

### Dependencies

- The guided setup of spec 007, and the re-amping player.
- A real pedal, on Windows and on macOS, to accept story 1. The effects not touching the song was read in the
  firmware's source, not yet heard.
