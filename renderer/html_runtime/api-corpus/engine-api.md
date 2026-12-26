# Papermorph engine API

## G

G(...)

Pinned Papermorph engine helper.

Source: engine.js:376

## path

function path(parent, d, attrs = {}, o = {})

Pinned Papermorph engine helper.

Source: engine.js:377

## T

function T(parent, str, { x = 0, y = 0, size = 30, fill = COL.chalk, font = UI, weight = 500, anchor = 'start', o = 1 } = {})

Pinned Papermorph engine helper.

Source: engine.js:382

## F

F(...)

Pinned Papermorph engine helper.

Source: engine.js:558

## R

R(...)

Pinned Papermorph engine helper.

Source: engine.js:559

## E

E(...)

Pinned Papermorph engine helper.

Source: engine.js:560

## TX

TX(...)

Pinned Papermorph engine helper.

Source: engine.js:561

## texGraphic

function texGraphic(tex)

A copy of the formula's MathJax drawing: units of 1/1000 em, baseline at y = 0; viewBox is [x, y, width, height].

Source: engine.js:573

## texPart

function texPart(el, name)

The part of a TeX formula marked \class{name}{...}, ready for tw/fx on c_color and o. MathJax places the part with its own transform, so the tweens act on a group inside it.

Source: engine.js:590

## M

function M(parent, parts, { x = 0, y = 0, size = 36, fill = COL.chalk, anchor = 'middle', o = 1, s = 1 } = {})

Math expression from parts: 'text' | F(n,d) | R(x) | E(exp) | OV(digits) | TX(tex). Baseline at y; anchor start/middle/end. _ascent and _descent are the TeX parts' height above and below the baseline (0 without TX).

Source: engine.js:606

## chip

function chip(parent, parts, color, { x = 0, y = 0, o = 1, s = 1, size = 34 } = {})

Pill-shaped number token, centred on (x, y).

Source: engine.js:673

## tokens

function tokens(parent, items, { x = 0, y = 0, size = 44, fill = COL.chalk, anchor = 'start', o = 1 } = {})

A row of math tokens laid out left to right. Items: string | parts array | { t, fill }. Each token is centred on its own x, so it can move alone (swaps, sliding parentheses). Spacing comes from the strings.

Source: engine.js:690

## layRow

function layRow(els, { x, y, size, anchor }, move)

Place a row's tokens side by side. Each token keeps its planned centre in _px, so later steps can be planned before earlier tweens have run.

Source: engine.js:699

## collapse

function collapse(row, i, j, parts, t0, { color = COL.task, fill = COL.chalk, live = false } = {})

One simplification step: box tokens i..j, shrink them into a single result token, then close the gap. Returns the new row. live = true runs on the question clock (inside ask) instead of the lesson clock.

Source: engine.js:707

## io

io(...)

Pinned Papermorph engine helper.

Source: engine.js:747

## out

out(...)

Pinned Papermorph engine helper.

Source: engine.js:748

## back

back(...)

Pinned Papermorph engine helper.

Source: engine.js:749

## lin

lin(...)

Pinned Papermorph engine helper.

Source: engine.js:750

## tw

tw(...)

Pinned Papermorph engine helper.

Source: engine.js:764

## prog

prog(...)

Pinned Papermorph engine helper.

Source: engine.js:765

## show

show(...)

Pinned Papermorph engine helper.

Source: engine.js:766

## hide

hide(...)

Pinned Papermorph engine helper.

Source: engine.js:767

## draw

draw(...)

Pinned Papermorph engine helper.

Source: engine.js:768

## pop

pop(...)

Pinned Papermorph engine helper.

Source: engine.js:769

## pulse

pulse(...)

Pinned Papermorph engine helper.

Source: engine.js:770

## stream

function stream(t, str, t0, dur)

Pinned Papermorph engine helper.

Source: engine.js:775

## mix

function mix(a, b, q)

Pinned Papermorph engine helper.

Source: engine.js:787

## soft

soft(...)

Pinned Papermorph engine helper.

Source: engine.js:829

## camera

function camera(p, D, { box, x = SW / 2, y = SH / 2, z, r = 0, bg = COL.board } = {})

Pinned Papermorph engine helper.

Source: engine.js:844

## scene

scene(...)

Pinned Papermorph engine helper.

Source: engine.js:912

## X

X(...)

Pinned Papermorph engine helper.

Source: engine.js:915

## num

num(...)

Pinned Papermorph engine helper.

Source: engine.js:916

## reset

function reset()

Pinned Papermorph engine helper.

Source: engine.js:917

## tick

function tick(v)

Pinned Papermorph engine helper.

Source: engine.js:922

## dot

function dot(key, v, r = 9, name = v)

Pinned Papermorph engine helper.

Source: engine.js:928

## arrow

arrow(...)

Pinned Papermorph engine helper.

Source: engine.js:933

## panel

function panel(t0)

Pinned Papermorph engine helper.

Source: engine.js:934

## retire

function retire(e)

Take a beat's old picture away on wall time: a 150 ms fade, then out of rendering. On the beat clock the fade would wait for the new clip's audio to start (a few hundred ms in Firefox) with the old, frozen scene still showing. While seeking, the pictures passed on the way were never seen: they go at once. It then leaves the page: a long film otherwise keeps every earlier beat's picture (a documentary's maps: megabytes).

Source: engine.js:948

## header

function header(p, str, t0, x = 1000, y = 170)

Pinned Papermorph engine helper.

Source: engine.js:954

## fx

fx(...)

Pinned Papermorph engine helper.

Source: engine.js:962

## fxp

fxp(...)

Pinned Papermorph engine helper.

Source: engine.js:963

## finishFx

finishFx(...)

Pinned Papermorph engine helper.

Source: engine.js:964

## pulseFx

pulseFx(...)

Pinned Papermorph engine helper.

Source: engine.js:965

## shakeFx

shakeFx(...)

Pinned Papermorph engine helper.

Source: engine.js:966

## floatText

function floatText(str, x, y, colr)

Pinned Papermorph engine helper.

Source: engine.js:967

## TF

TF(...)

Pinned Papermorph engine helper.

Source: engine.js:973

## boot

function boot()

Start the lesson once the chapter page has defined CHAPTER and BEATS. ?beat=N&t=S opens a paused frame, for reviewing a single moment.

Source: engine.js:2362
