# Ecoline Studio — Commercial Proposal

**Prepared for:** [Client name] · **Prepared by:** Firas Glai · **Date:** 2026-11-20
**Reference:** Ecoline Studio v1.0.2 — AI educational video production studio (Windows desktop)
**Companion document:** [Product specification](client-facing-document.md)

---

## 1. What is on the table

Ecoline Studio is the production engine behind your educational platform. The platform you already own distributes lessons; this is the system that *creates* them — it turns a described lesson into an approved teaching plan, into animation code, into a rendered, narrated, exported video.

It is complete and working software, not a concept:

- A four-process desktop application: interface, privileged host, long-running worker, isolated render and AI processes.
- The full authoring path: projects, scenes, code editor, isolated rendering, cached previews, sequence timeline, soundtrack, transitions and one-click MP4 export at 1920 × 1080.
- The full AI path: a guided interview, two human approval gates, immutable versioned planning documents, AI code composition, and a pre-render static gate that rejects broken animation code *before* a render is spent on it.
- Production hardening: self-provisioning first-run setup, a signed release pipeline producing Windows installers, signed self-update, 61 automated test suites, 69 machine-checked data contracts.

**Current state:** feature-complete and automatically verified. Seven named items remain before I would call it release-signed-off — they are listed in section 4 of the specification and they are what this proposal closes.

---

## 2. Why this is not priced like the platform build

The platform I delivered previously was a web application with a conventional shape: screens, data, API. This is a different class of work:

| | Platform build (delivered) | Ecoline Studio |
|---|---|---|
| Processes to coordinate | 1 | 4, with a strict privilege boundary between them |
| Executing untrusted generated code safely | not applicable | core requirement, enforced in 3 layers |
| Machine-checked data contracts | — | 69 |
| Automated test suites | standard coverage | 61 suites across three languages |
| Install and update story | hosted, nothing to install | installer, self-provisioning runtime, signed auto-update |
| Documented engineering decisions | — | 52 records |
| Languages | 1 primary | 3 (interface, systems host, worker) |

This system is **larger and riskier than the platform it feeds**, and it is the asset that produces the platform's actual product. Pricing it below the platform would invert the value of the two.

For context, the codebase is roughly 43,000 lines of production code across three languages, excluding tests, documentation and the data contracts. At any reasonable senior contract rate, the delivered engineering sits in the **8,000–15,000 USDT** band.

---

## 3. Three ways to do this

All three deliver the same working software. They differ in **what you own** and **how you pay**. Pick the one that matches how you want this asset to sit on your side of the table.

### Option A — Full ownership
**7,500 USDT**

You own it outright. This is the clean, no-strings option.

- Complete source code, build pipeline and signing setup transferred to you.
- Full intellectual-property assignment: you own the product, the code and the right to sell, license or rebrand it.
- All seven remaining release items closed: clean-machine install test, the hands-on acceptance matrix on a freshly installed build, refreshed AI evaluation run, hosted continuous integration observed green, public update endpoint, and the two housekeeping items.
- Signed Windows installer, published update channel, written handover documentation (this specification plus an operations runbook).
- **30 days** of post-delivery defect support included.

*Payment:* 30% on acceptance of this proposal · 40% on the clean-machine install test passing · 30% on signed handover.

---

### Option B — Partnership (recommended if you want me invested, not just paid)
**4,500 USDT + equity**

This is the honest version of the co-founder conversation. I am genuinely open to it — on terms that make it a partnership rather than a discount.

- Everything in Option A, at a **40% reduction in cash**.
- In exchange: a **technical co-founder / CTO position** with a written equity grant.
- **Minimum terms I would need:** a defined equity percentage recorded on the cap table, a standard 4-year vest with a 1-year cliff, the position and decision rights written into the shareholders' agreement, and either a modest monthly stipend or a defined revenue share once the platform is earning.
- Continued ownership of the technical roadmap for the engine, and first right to build the next engine milestones.

**The reasoning, plainly:** a title with no instrument behind it is a discount, not a partnership. Equity is illiquid and may be worth nothing — so for it to compensate a 3,000 USDT cash reduction plus ongoing involvement, the grant has to be meaningful and documented. If you want this route, the equity document is the deliverable we negotiate first, before a line of further work.

*Payment:* 50% on signature of the equity agreement · 50% on signed handover.

---

### Option C — Licensed engine (lowest cash outlay)
**3,000 USDT + 400 USDT / month**

You get the engine to use; I keep ownership and keep it running.

- Exclusive licence to use Ecoline Studio to produce content for your educational platform, in your vertical.
- All seven remaining release items closed; signed installer and update channel maintained by me.
- The monthly fee covers: hosting the update channel, engine and dependency upgrades, defect fixes, and up to **4 hours** of change requests per month.
- Source code stays with me, with an **escrow clause**: if I stop maintaining it or we part ways, the source transfers to you at no further cost.
- Convertible: at any point in the first 12 months you may buy out to full ownership (Option A) for **6,000 USDT**, minus 50% of the monthly fees already paid.

*Payment:* 3,000 USDT on acceptance · monthly in advance thereafter.

---

## 4. What every option includes

- The working software as described in the [product specification](client-facing-document.md), feature for feature.
- Closure of the seven named pre-release items.
- A signed Windows installer and a working update channel.
- Written handover: this specification, an operations runbook, and the architecture map of the codebase.
- A 30-day defect window (Options A and B) or continuous maintenance (Option C).

## 5. What is not included

Priced separately, on request:

- **macOS or Linux builds.** The code is portable; the installers, signing and acceptance for a second platform are their own piece of work.
- **Bundling the heavy dependencies** (render engine, FFmpeg, fonts, a LaTeX distribution) inside the installer.
- **Resolving the optional physics add-on's licensing** so it can legally be redistributed with the product.
- **New features** beyond the specification: voice-over generation, subtitles, multi-track audio, clip splitting, cloud rendering, collaboration, a web version, or multi-scene AI generation in one pass. All are deliberate non-goals of this version — see section 7 of the specification.
- **Model usage costs.** The AI features run on *your own* command-line tool sign-in. The product never holds a key and never bills through me; whatever the model provider charges is yours directly, and it is the only running cost this software has.

## 6. Why the ongoing relationship matters more than the price

Two things about this system are worth saying out loud, because they affect what it costs you *after* delivery:

1. **It has no server bill.** Everything runs on the end user's machine. There is no cloud rendering cost, no storage cost, no per-video cost. Your only variable cost is the AI model usage, paid directly by whoever is using it.
2. **It is built to be handed over.** 69 machine-checked contracts, 61 test suites, 52 recorded decisions and a full specification exist precisely so that this is not a codebase only I can touch. That is deliberate, and it is a large part of what the price bought.

---

## 7. Validity

This proposal is valid for **21 days** from the date above. Scope is fixed to the specification document; changes to scope are re-quoted before work starts.

**Recommended path:** Option A if you want this asset on your balance sheet with no entanglement. Option B if you want me building the roadmap with you. Option C if cash is the constraint right now and you would rather convert later.

---

*Prepared by Firas Glai. Figures in USDT. Contact details on request.*
