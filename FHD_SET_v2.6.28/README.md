# FHD_SET v2.6.28

Space Rangers HD: A War Apart (2.1.2500) mod adding 22 Gaalian equipment sets (110 items) with custom random weight ranges and a custom 3D tablet icon for `FHDSET_SearchTool`.

## Random Weight Ranges (v2.6.28)
- Energy weapons: `20–30 t`
- Splinter weapons: `25–35 t`
- Missile weapons: `10–25 t`
- Fuel tanks: `15–35 t`
- Regular equipment: `15–30 t`

## Search Module Icon (Direct `DATA\`, No `.pkg`)
- Source PNG: `src/assets/FHD_SET/ItemsUseless/2FHDSET_SearchTool_s.png` (`38×38` RGBA)
- Built GI Type 2 path: `Mods\FHD_MODS\FHD_SET\DATA\ItemsUseless\2FHDSET_SearchTool_s.gi`
- Registered in `CFG/CacheData.dat` under `Bm.ItemsUseless.2FHDSET_SearchTool_s`

## v2.6.28 Fixes
- Moved `MigrateWeightsV269` hook from `Boot.107` to `Ensure.132` so existing saves migrate properly.
- Added `PlanetOwner(pl)==None` guard before `ShopItems(pl)`.
- Re-encoded `2FHDSET_SearchTool_s.gi` to canonical premultiplied + cropped GI Type 2 (`t2L3`).
- Included `build.py` in `SOURCE`.

## v2.6.28 Fix
- Re-encoded `DATA/ItemsUseless/2FHDSET_SearchTool_s.gi` directly with `SRHD ModKit` (`srhd_modkit.image_codec.write_gi(..., mode='2')` + `verify_gi`) — fixes diagonal RLE row-termination stripes caused by early row stop.

## v2.6.28
- Colorized `FHDSET_SearchTool` set list (all 18 visible entries): dark-blue set names (`<color=0,50,150>`) and dark-green GTL levels (`<color=0,115,40>`), non-nested `[N/5]` active badge (`<color=80,255,110>`).

## v2.6.28
- Matched `FHDSET_SearchTool` set name color to the item title cyan (`<color=57,239,255>`).

## v2.6.28
- Reverted GTL text color in `FHDSET_SearchTool` back to default white/plain text (keeping cyan set names `<color=57,239,255>` and green `[N/5]` active badge).

## v2.6.28
- `FHDSET_SearchTool` set names changed to warm brown (`<color=205,133,63>`) and GTL levels colored cyan (`<color=57,239,255>`), keeping `[N/5]` active badge green (`<color=80,255,110>`).
