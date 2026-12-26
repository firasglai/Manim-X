# Papermorph math API

## vAxis

function vAxis(p, { x, Yf, lo, hi, step = 1, t0 = .1, unit = '' })

Vertical number line at x; Yf maps a value to its y. Labels sit on the left.

Source: math.js:11

## thermometer

function thermometer(p, { x = 800, bottom = 600, top = 200, lo = -10, hi = 15, step = 5, value = 0, color = COL.nat } = {})

Thermometer from lo (bottom) to hi (top). set(v, t0, run) moves the column; run = tw (lesson) or fx (answer).

Source: math.js:21

## fracRow

function fracRow(p, items, { x = 800, y = 300, size = 60, anchor = 'middle', o = 0 } = {})

A row of fractions and symbols whose numerators and denominators can be struck out one by one. items: { f: [n, d], fill } | 'symbol text'. The fraction bars sit on y.

Source: math.js:35

## reduce

function reduce(row, k, part, value, color, t0, run = tw)

Strike the numerator ('num') or denominator ('den') of fraction k and write its reduced value beside it.

Source: math.js:56

## rect

function rect(p, x, y, w, h, fill, o = 0, stroke = 'none')

Pinned Papermorph math helper.

Source: math.js:64

## bracketH

function bracketH(p, x1, x2, y, label, color, t0)

Pinned Papermorph math helper.

Source: math.js:67

## pointRow

function pointRow(p, digits, x, y, places, { size = 72, fill = COL.chalk, sign = '' } = {})

Digits in evenly spaced slots with a decimal point that can hop between them. places = digits after the point (0 = point at the far right, hidden).

Source: math.js:75

## balance

function balance(p, { x = 800, y = 330, L = 300 } = {})

A balance scale. Its pans hang from the beam ends; tilt(deg, t0) rocks it (positive: left side down).

Source: math.js:104

## atile

function atile(p, kind, x, y, neg = false, o = 0)

Pinned Papermorph math helper.

Source: math.js:132

## tileRow

tileRow(...)

n tiles of a kind in a row starting at x.

Source: math.js:140

## cancel

function cancel(pos, negs, t0)

Pair each negative tile with a positive one: they move together and vanish.

Source: math.js:142

## ray

function ray(p, v, closed, dir, t0, color = COL.task, run = tw)

Solution ray on the number line: endpoint v, closed or open circle, dir +1 (right) or −1 (left).

Source: math.js:151

## segment

function segment(p, a, b, ca, cb, t0, color = COL.task, run = tw)

Segment between a and b on the number line, each end open or closed.

Source: math.js:162

## eqLine

function eqLine(p, L, R, y, t0, { xEq = 760, fill = COL.chalk, size = 50, note, sym = '=', symFill, noteX = 1180 } = {})

One line of an equation or inequality with its sign at xEq, so a column of steps lines up. note: grey hint on the right.

Source: math.js:177

## dataLine

function dataLine(p, { lo, hi, x0 = 200, x1 = 1400, y = 600, step = 1, every = 1, t0 = .1, r = 13, size = 22, shape = 'dot' })

Axis for data from lo to hi drawn between x0 and x1 at baseline y; every: label every n-th tick. shape 'x' draws line-plot crosses instead of dots. Returns D: D.V(value) -> x; D.dot(v, color, t0) stacks a dot above v; D.mark(v, color, t0, label) is a balance triangle under the axis that can slide with D.slide(mark, v, t0).

Source: math.js:191

## die

function die(p, n, x, y, s = 96, o = 0)

Pinned Papermorph math helper.

Source: math.js:236

## spinner

function spinner(p, cx, cy, r, t0, cols = SPIN)

Pinned Papermorph math helper.

Source: math.js:244

## outline

function outline(p, sp, ks, color, t0, run = tw)

Outline some spinner sections: a bright border that fades in.

Source: math.js:259

## coin

function coin(p, side, x, y, t0, r = 34, run = tw)

A coin face.

Source: math.js:263

## axes

function axes(p, { x0, y0, w, h, xs: [xlo, xhi, xst], ys: [ylo, yhi, yst], xl, yl, t0, ybreak })

Axes with a scale on each; returns value -> pixel maps. ybreak draws a zigzag when y does not start at 0.

Source: math.js:272

## areaGrid

function areaGrid(p, x0, y0, ws, hs, colLab, rowLab, t0, { size = 40 } = {})

Area grid from (x0, y0): column widths ws, row heights hs, factor terms along the top and the left side.

Source: math.js:289

## arc

function arc(p, x1, y1, x2, y2, h, color, t0, run = tw)

A curved arrow from (x1, y1) to (x2, y2) bending up (h < 0) or down (h > 0).

Source: math.js:310

## mathW

mathW(...)

Width of math parts at a size, without leaving anything on the stage.

Source: math.js:318

## frac

function frac(p, top, bot, x, y, t0, { size = 56, fill = COL.chalk, anchor = 'start', topFill, botFill } = {})

A built-up fraction whose top and bottom are math parts (they may hold radicals); bar on y. Returns { g, w, t, b, x0 }.

Source: math.js:320

## plane

function plane(p, { cx = 800, cy = 450, u = 50, x0 = -6, x1 = 6, y0 = -6, y1 = 6, t0 = .1, labels = true, step = 1 } = {})

Grid centred on the origin at (cx, cy); u pixels per unit; x from x0 to x1, y from y0 to y1. Returns { g, PX, PY, u, ... } with helpers to plot points, walk to a point, and draw lines. The grid stays in p; marks go into P.layer (set it to the current panel so marks clear with the step) or opts.into.

Source: math.js:335

## numberLine

function numberLine(t0 = .1, lo = -8, hi = 8)

Integer number line from lo to hi with arrows at both ends, drawn into S.line.

Source: math.js:476

## move

function move(p, a, b, y, t0, run = tw)

A move along the number line from a to b, drawn as an arrow at height y. run = tw (lesson) or fx (answer).

Source: math.js:485

## landDot

function landDot(p, v, t0, color = COL.chalk, run = tw)

Pinned Papermorph math helper.

Source: math.js:495

## tile

function tile(p, sign, x, y, o = 0)

Pinned Papermorph math helper.

Source: math.js:501

## tiles

tiles(...)

Pinned Papermorph math helper.

Source: math.js:507

## popAll

popAll(...)

Pinned Papermorph math helper.

Source: math.js:508

## cancelPairs

function cancelPairs(p, tops, bottoms, t0)

Circle each plus/minus pair, then let the pairs vanish: they make zero.

Source: math.js:510

## brace

function brace(p, a, b, y, label, color, t0)

Pinned Papermorph math helper.

Source: math.js:519
