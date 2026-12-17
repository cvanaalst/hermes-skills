.models = ((.models | map(
  if .id == "lg-g6-65" then
    .rank = 1
    | .why = "2.316 nits @10% / 432 full-field, DV, 4x HDMI 2.1 48Gbps, 9,2 ms input lag (AVForums, 65-inch, Mar 2026)"
  elif .id == "tcl-c8l-65" then
    .rank = 2
    | .status = "active"
    | .reinstated_week = "2026-W49"
    | .drop_reason = "Coolblue out of stock on both W47 (22 Nov) and W48 (29 Nov) runs - tracked-source drop, not a market exit. REINSTATED 2026-W49: Coolblue product page showed InStock at EUR 1.799 on 5 Dec 2026; the Sunday run should confirm or re-drop."
    | .why = "2.040 zones, 3.764 nits @10% / 674 full-field, DV, 4x HDMI 2.1 144Hz (FlatpanelsHD, 65-inch, Sep 2026) · the brightest LCD per euro; the old 'under EUR 1.200' claim is retired - it trades at EUR 1.799"
  elif .id == "samsung-s95h-65" then .rank = 4
  elif .id == "samsung-r95h-65" then .rank = 5
  elif .id == "samsung-s99h-65" then .rank = 6
  elif .id == "sony-bravia-8-ii-65" then .rank = 7
  elif .id == "lg-c6-65" then
    .rank = 8
    | .why = "1.402 nits @10% / 245 full-field, DV, 4x HDMI 2.1, 9,1 ms (AVForums 65-inch) · no longer the value pick: after Black Friday it sits within EUR 70 of the brighter G6"
  elif .id == "hisense-ur9s-65" then
    .rank = 9
    | .why = "3.201 nits @10% / 905 full-field, 92% BT.2020, 980 zones (AVForums, 65-inch, Oct 2026) · VIDAA ads, 3x HDMI 2.1, 24,6 ms game lag; RTINGS counts 1.056 zones for the UR9SG sibling"
  elif .id == "samsung-s90h-65" then
    .rank = 10
    | .why = "QD-OLED, LCD-like brightness · glossier than S95H/S99H, no DV; post-Black-Friday the price reverted, so read the W49 column before buying"
  elif .id == "philips-oled811-65" then .rank = 11
  elif .id == "philips-oled951-65" then .rank = 12
  elif .id == "sony-bravia-9-ii-65" then .rank = 13
  else . end
)) + [{
  "id": "lg-b6-65",
  "rank": 3,
  "name": "LG B6 65\"",
  "panel": "WOLED (OLED SE)",
  "shop": "Coolblue",
  "url": "https://www.coolblue.be/en/product/977602/lg-oled-65-inches-b6-2026.html",
  "why": "835-895 nits @10% / 154 full-field, 8,9 ms, DV, 4x HDMI 2.1 48Gbps (TechRadar, 65-inch tested, May 2026; choose.tv 65-inch ~800 nits) · OLED SE panel has no polariser, so reflections show in a bright room",
  "status": "new",
  "added_week": "2026-W49",
  "history": {},
  "availability": {},
  "last_checked": "2026-12-05 11:20 UTC"
}])
