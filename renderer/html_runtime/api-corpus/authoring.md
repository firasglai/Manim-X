# EVS HTML authoring

## scene-contract

An EVS HTML scene is one HTML document with one runtime stylesheet, one runtime engine script, one `evs-scene` JSON data block and one authored script.

The application-owned entry point is `BEATS`. Define `const CHAPTER` and `const BEATS`, then call `boot()`. Silent beats use `{ id, title, dur, run }`.

Declare beat timing in `<script type="application/json" id="evs-scene">` as `{ beats, resources, objects, groups }`.

Every declared object ID must be stable, unique and present in the approved scene specification. Groups name intentional visual collections.

Mark generated elements with `data-evs-id` equal to the declared object ID. Do not invent runtime hashes, browser identity or manifest renderer fields in source.

The isolated renderer seeks the beat clock. Do not use wall-clock timers, animation frames, fetch, window, document or Date.



## boot

boot()

Start the lesson after CHAPTER and BEATS are defined. EVS scenes call boot() from the authored script.



## BEATS

BEATS

The application-owned HTML entry point. Each beat is `{id, title, dur, run}` for silent EVS scenes. `run` draws the beat on the stage.



## CHAPTER

CHAPTER

Scene metadata `{number, title, minutes, language}`. language follows the frozen output language.
