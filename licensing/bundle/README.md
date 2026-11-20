# Bundled first-run licence

Drop a signed licence here as `licence.json` before building an installer for a
client, and the app seeds itself from it on first launch instead of showing the
activation screen:

```powershell
node licensing/sign-license.mjs zein
copy licensing\out\zein.json licensing\bundle\licence.json
```

`licence.json` is gitignored: it names a specific customer and does not belong
in the repository. This README is committed only so the directory exists, since
the bundle is wired into `tauri.conf.json` as a resource glob.

A bundled licence carries no authority of its own. It is verified against the
embedded public key like any other token, and the first successful refresh
replaces it. Building with no `licence.json` here is fine — the app then asks
for a licence on first run, which is what you want for a build that is not for
one named client.
