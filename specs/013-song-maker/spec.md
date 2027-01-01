# Feature Specification: Song maker, the assistant makes a song or a loop to play along with

**Feature Branch**: `assistant-song-maker`

**Created**: 2026-12-30

**Status**: Accepted, being built

**Input**: Let the AI Assistant make a song with separate parts (drums, bass, guitar, keys and so on) from a request
such as "a slow blues in A at 70 bpm", and put it in the Backing track song list with its parts already separated. It is
an option the user turns on, and the instrument samples are an optional download.

**Changed 2026-12-31**: the owner, after trying it: "the Ai Assistant doesn't have any options for creating a song or
loop sample." The choice is now always on the Assistant screen (FR-013), and loops are added (story 5, FR-021 to FR-024).

## User Scenarios & Testing

### User Story 1 - Ask for a song and play along with it (Priority: P1)

A guitarist types "a slow blues in A at 70 bpm". Studio shows the plan of the song (title, style, key, tempo, sections,
chords, parts). They press one button, and a short time later the song is in the Backing track list, with its parts.

**Why this priority**: It is the feature.

**Independent Test**: With the option on and the band installed, ask for a song, make it, leave the guitar out and play.

**Acceptance Scenarios**:

1. **Given** the option is on, **When** the person asks for a song with a key and a tempo, **Then** the plan has that key
   and that tempo, whichever model answered.
2. **Given** a plan, **When** the person presses **Make the song**, **Then** it is played by Studio's own band on this
   computer, with its progress shown, and can be cancelled.
3. **Given** a finished song, **Then** it is in the Backing track list like any other, its parts named (drums, bass,
   guitar and so on), each of which can be left out, heard alone or levelled at once, without splitting.
4. **Given** all parts at their first level, **Then** what is heard is the finished mix.
5. **Given** a request for an existing song or an artist, **Then** the song is an original in that spirit, and the plan
   says so.

---

### User Story 2 - Turn it on and install the band (Priority: P1)

Someone who wants this turns it on, sees what will be downloaded, from where and how large it is, and installs it.

**Why this priority**: Story 1 cannot be used without it.

**Independent Test**: On a computer without it, turn the option on and follow only what the screen says.

**Acceptance Scenarios**:

1. **Given** the option is off (the default), **Then** the Assistant screen offers **Patches**, **Song** and **Loop**;
   nothing is downloaded, and the requests to the providers and the assistant app service are exactly as they are
   without this feature.
2. **When** the person chooses **Song** or **Loop** while the option is off or the band is missing, **Then** the same
   screen says what it does and has the switch and the band's download with its size and progress.
3. **When** the person sees the band there or on its page in the Backing track, **Then** the source, the download size, the disk space and the credits of
   the instruments are shown before anything is downloaded.
4. **Given** a download that stops, **When** it is started again, **Then** it goes on from where it was.
5. **When** the person removes the band, **Then** only what was installed for it goes. The songs made stay.

---

### User Story 3 - Change the plan before making it (Priority: P2)

The plan is close, but the person wants it in E, a little faster and without the organ.

**Why this priority**: It corrects a model that misunderstood, and saves asking again.

**Independent Test**: Change key, tempo and parts on the plan, make the song, and check the three in the result.

**Acceptance Scenarios**:

1. **Given** a plan, **When** the key is changed, **Then** every chord moves with it.
2. **Given** a plan, **Then** its tempo, its parts and its title can be changed too, without asking the model again.

---

### User Story 4 - Ask from your own assistant app (Priority: P3)

The person's own assistant app, connected to Studio, offers a song. Its plan appears in Studio.

**Why this priority**: The service exists, and this gives it the same ability.

**Independent Test**: With the service and the option on, send a plan from an assistant app and make the song.

**Acceptance Scenarios**:

1. **Given** the option is off, **Then** the service does not list the song tool.
2. **Given** a plan offered by an app, **Then** nothing is made until the person presses the button in Studio.

---

### User Story 5 - A loop (Priority: P1)

The person asks for "a 4 bar rock drum loop at 120", makes it, and plays over it for as long as they like, or saves it
as a WAV file for another program.

**Why this priority**: The owner asked for it by name.

**Independent Test**: Make a drum loop and a loop of the whole band, let each go round for a minute, and listen for the
place where it starts over.

**Acceptance Scenarios**:

1. **Given** a request that names a number of bars or the instruments, **Then** the plan has them: one instrument alone
   is enough.
2. **Given** a finished loop, **Then** it is in the Backing track list, set to repeat, and where it starts over cannot
   be heard.
3. **When** the person chooses **Save as WAV**, **Then** the file is exactly as long as its bars, and sounds as the
   parts are set in the player.

---

### Edge Cases

- A loop of 3, 5 or 16 bars is asked for: the nearest length there is, and the plan shows it.
- A loop shorter than a second (one bar of a fast ballad): refused with the reason; the player holds no shorter song.

- A style the band does not play (metal, reggae): the closest one is chosen, the plan shows which, and an
  online model says so in its note.
- An answer that breaks the rules: it is repaired where the repair is certain, asked for once more otherwise, and then
  refused with a message.
- A request that is not for a song: a song is planned all the same; nothing is made until the person asks.
- The disk is nearly full, Studio closes, or the computer sleeps while a song is being made: no half-made song is listed.
- A song is playing or being split, or the band is being installed: making a song waits or says which one is in the way.
- The option is turned off while the band is installed: the band stays on disk until it is removed, and the page says so.
- A computer that cannot run the band: the page says why before any download.

## Requirements

### Functional Requirements

**The request and the plan**

- **FR-001**: The model MUST answer with a description of the song from fixed lists (style, key, tempo, sections,
  chords, parts). Nothing a model writes may be run as code or used as a file name, path or address.
- **FR-002**: Every description MUST be checked by Studio before it is shown, and again by the program that plays it.
- **FR-003**: A key, a tempo, and the instruments wanted or not wanted, when stated in the request, MUST be kept,
  whatever the model answered. A model's note MUST NOT contradict the plan; a model on this computer gives none.
- **FR-004**: It MUST work with every provider of the Assistant. A model on this computer is asked for less (it chooses
  chord progressions, it does not write them), so that a small one gives a song that is musically right.
- **FR-005**: The plan MUST be shown before the song is made, and its title, key, tempo and parts can be changed there.
- **FR-006**: Only the request and Studio's instructions are sent to an online provider. Making the song sends nothing.

**The song**

- **FR-007**: The song MUST be made on this computer, from the installed instruments.
- **FR-008**: The parts added together MUST be the mix, to within 60 dB, and no part may clip by itself.
- **FR-009**: Every note of the pitched instruments MUST be in tune within 20 cents, and every guitar shape MUST hold
  only notes of its chord. Both are checked by a program for every key, chord and style offered.
- **FR-010**: A finished song MUST be a Backing track song like any other (spec 012), with its parts named, and MUST
  keep the plan it was made from.
- **FR-011**: Making a song MUST show progress and be cancellable. A cancelled or failed one MUST leave nothing behind.
- **FR-012**: The same plan MUST give the same song. **Make another version** changes only the performance.

**Turning it on**

- **FR-013**: The option MUST be off by default. The Assistant screen MUST always offer **Patches**, **Song** and
  **Loop**, and MUST have the switch and the band's download there when one of them is missing. While the option is off,
  nothing is downloaded, and what is sent to a provider and the assistant app service are unchanged.
- **FR-014**: The band (the program that plays and the instrument samples) MUST be a separate download, started only by
  the person, from a pinned address with each file checked. Studio's own download grows by less than 1 MB.
- **FR-015**: The instruments' credits MUST be shown on the band's page and in `THIRD_PARTY.md`. The Salamander Grand
  Piano (Alexander Holm, CC BY 3.0) MUST be credited wherever a song that uses it is described, with the changes made.
- **FR-016**: GarageBand loops used for comparison during development MUST NOT be distributed.

**Loops**

- **FR-021**: A loop MUST be 1, 2, 4 or 8 bars of any parts, one alone included, and exactly as long as its bars at its
  tempo, to the nearest sample.
- **FR-022**: A loop MUST follow itself without a click, a gap or a change of level: what rings past its end is heard at
  its start, and its effects and levels are those of a loop that has been going round.
- **FR-023**: The player MUST repeat a loop sample by sample, without the short fade it gives other passages.
- **FR-024**: A loop MUST be saved set to repeat, and the person can save it as a WAV file, as its parts are set.

**Everywhere**

- **FR-017**: Every action MUST be an operation of Studio's API, in its reference. Other programs (spec 012, FR-023)
  MUST NOT be able to turn the option on, or install or remove the band.
- **FR-018**: Every text MUST be in the translation catalogue, in all five languages. The manual covers it in English
  and Brazilian Portuguese.
- **FR-019**: Tests MUST run without the band, the network, a provider or a pedal.
- **FR-020**: It MUST work on Windows and macOS, as the splitting tool does.

### Key Entities

- **Plan**: title, style, key, tempo, sections (name, strength, chords per bar), their order, and the parts.
- **Style**: a way of playing the band knows. It fixes the metre, a sensible tempo range, the progressions a small model
  may choose, and the parts it can have.
- **Band**: the add-on: the program that plays, and the instrument samples.

## Success Criteria

- **SC-001**: With the band installed, a song of 2 to 3 minutes is ready within 1 minute of pressing the button, on the
  computer of the measurements (Apple M4).
- **SC-002**: 20 of 20 test requests that name a key and a tempo give a plan with both, with the smallest local model.
- **SC-003**: The owner judges at least one song of every style good enough to play along with, by ear.
- **SC-004**: With the option off, the assistant's tests pass unchanged, and someone who has never opened the Backing
  track finds how to make a song from the Assistant screen alone.
- **SC-005**: With the network off, a plan already shown is made into a song.
- **SC-006**: In a loop of every style, the step across the seam is no larger than the steps the music has beside it,
  and the parts add up to the mix to within 60 dB.

## Assumptions

- The band plays the eight styles of the demo songs, whose sound the owner has heard. More styles come later.
- No sung or played melody: the person's guitar is the lead. No lyrics.
- Songs are 30 seconds to 6 minutes long. Chords change at most twice in a bar.
- It builds on the Backing track (spec 012) and on its demo songs, which add part names (organ, percussion, strings).

## Clarifications

Answered by the owner on 2026-12-30:

- Is the plan shown before a song is made? Yes, and it can be changed (FR-005).
- Which instrument set? The lossless one, about 195 MB (research R4).
- Where is it published? As a release of the owner's repository, as the demo songs are. Nothing is uploaded before the
  owner approves the text.
- How much does the model compose? Online models write chords; models on this computer choose tested progressions
  (FR-004).
