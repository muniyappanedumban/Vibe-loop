"""The eleven designs the owner chose on 3 Dec 2026 (previews: design-previews/; number 4 was left out). Colours only: how each one lays the
app out is in mobile/src/theme/eleven.ts. Every one is OFF until the admin switches it on, and each colour here passes the tests for readable text.

A row: Glow colours, Hush colours, corners, bar, heading weight, text size. Colours: primary, secondary, accent, bg, surface, ink, border, tertiary | dark: bg, surface, ink, border, primary."""
ROWS = {
    "still": (("#1F5A50", "#C7385B", "#C7385B", "#FBFCFC", "#F1F5F4", "#12302B", "#C6D3CF", "#163F38", "#0F1C1A", "#1B2D29", "#E6F0ED", "#38504A", "#4DA190"),
        ("#34566F", "#8A4B6D", "#8A4B6D", "#E6EBEE", "#F2F5F6", "#1F2D3A", "#B3C0C8", "#243C4E", "#11181F", "#1D2832", "#DFE8EF", "#364653", "#6599C0"), "sharp", "dock", 500, 1.0),
    "frontrow": (("#2F45F5", "#D02A2A", "#D02A2A", "#FFFFFF", "#EEF1FF", "#0D1445", "#C9D0F2", "#091EC3", "#0A0F35", "#161D52", "#F1F3FF", "#374084", "#7989FF"),
        ("#007A63", "#0A6F8F", "#0A6F8F", "#E9FBF4", "#FFFFFF", "#053B33", "#A3D9C8", "#005545", "#03261F", "#09312A", "#E2FFF6", "#22594C", "#2AA589"), "round", "pill", 800, 1.04),
    "monsoon": (("#0B5F64", "#A82349", "#A82349", "#CFE3DF", "#EEF7F5", "#0B2D33", "#A9C9C6", "#084246", "#0A1D27", "#122E3A", "#EEFCFB", "#2F5260", "#3AA299"),
        ("#4F35A8", "#8A2F78", "#8A2F78", "#DCD6F2", "#F1EDFC", "#251A4D", "#BFB5E2", "#372576", "#120C2B", "#241B4A", "#F3EFFF", "#453A73", "#9A80EA"), "round", "pill", 500, 1.0),
    "orbit": (("#5B2EE0", "#B80F78", "#B80F78", "#ECEAFB", "#F9F8FF", "#1C1357", "#A9A0E0", "#3C18A5", "#100A36", "#20185A", "#F0EDFF", "#4A3DA0", "#9D7BFF"),
        ("#006A83", "#4A3FB0", "#4A3FB0", "#DFF2F7", "#F5FCFE", "#06313F", "#8CC0CF", "#004A5C", "#03202B", "#092F3D", "#DFF8FF", "#1F5A6C", "#23A0BD"), "sharp", "pill", 700, 1.02),
    "sunday": (("#1C3480", "#B3154F", "#B3154F", "#FDFDFE", "#EEF2F8", "#111F4D", "#B9C3DA", "#14245A", "#0B1330", "#1A2449", "#F3F5FF", "#3C4876", "#788FE7"),
        ("#7C1741", "#5A2F86", "#5A2F86", "#F6E6EA", "#FFF7F9", "#4A0F2A", "#D3A4B3", "#57102D", "#2A0B1A", "#3D1628", "#FFEAF0", "#6A3048", "#E2688F"), "sharp", "dock", 500, 1.06),
    "sticker": (("#6A35EA", "#C81F45", "#C81F45", "#F1EAFF", "#FFFFFF", "#2A1657", "#CDBDF2", "#4313B6", "#20124A", "#2D1B5C", "#FBF7FF", "#5A4196", "#A27DF7"),
        ("#1A7660", "#8A5A00", "#8A5A00", "#DCEFE8", "#F6FFFB", "#12382F", "#A9D2C4", "#125343", "#0D2722", "#132F2A", "#E6FFF7", "#2F6053", "#32A489"), "round", "pill", 800, 1.04),
    "raga": (("#7A4D12", "#A8223F", "#A8223F", "#F3EEF3", "#FBF8FB", "#33142F", "#C5ADC2", "#55360D", "#25101F", "#341A2D", "#F8E9E4", "#6A4259", "#BF893A"),
        ("#3C4386", "#8A3A68", "#8A3A68", "#E4E6EE", "#F6F7FB", "#1C2145", "#A7ADC8", "#2A2F5E", "#141630", "#202344", "#EAECFB", "#42477A", "#8088D8"), "sharp", "dock", 500, 1.02),
    "intheloop": (("#0D4AA8", "#C01350", "#C01350", "#D8F0FB", "#F4FBFF", "#082B66", "#8FC0DD", "#093476", "#061E49", "#0B2957", "#EFFAFF", "#2D5C9C", "#4F93F0"),
        ("#5A4396", "#9C2F72", "#9C2F72", "#E6E1F3", "#F5F2FC", "#34265C", "#B9AEDB", "#3F2F69", "#1D1538", "#2B2150", "#F1ECFF", "#54458A", "#9A80E0"), "round", "pill", 600, 1.02),
    "yours": (("#1C7B3C", "#B8301F", "#B8301F", "#E9F1E4", "#FFFFFF", "#17301D", "#B9CDB4", "#14562A", "#0F2115", "#1A3022", "#ECF8EA", "#3A5C43", "#35A757"),
        ("#3F4A8A", "#0F6F62", "#0F6F62", "#E8E9EE", "#FFFFFF", "#23263A", "#BFC3D2", "#2C3461", "#14161F", "#20232F", "#EFF1FA", "#464C64", "#7D8BE0"), "soft", "dock", 700, 1.0),
    "boardroom": (("#1C4ED8", "#B8263C", "#B8263C", "#FFFFFF", "#F4F7FB", "#0C1C3A", "#CCD5E3", "#143797", "#0D1830", "#172544", "#F0F4FC", "#33456A", "#6189EF"),
        ("#0C6A55", "#2A4F9A", "#2A4F9A", "#FFFFFF", "#EAF3F0", "#0C2A24", "#C5D8D2", "#084A3C", "#0B211C", "#14302A", "#E8F6F2", "#2F5549", "#2AA588"), "sharp", "dock", 700, 0.95),
    "atrium": (("#27506B", "#B43A26", "#B43A26", "#F6F8F9", "#FFFFFF", "#1D2F3D", "#C5D0D7", "#1B384B", "#15222C", "#1C2D3A", "#EEF4F7", "#3B5261", "#579AC3"),
        ("#4B4468", "#8A3D63", "#8A3D63", "#F4F3F7", "#FFFFFF", "#2A2540", "#CDC9D9", "#353049", "#201C2E", "#2C2640", "#F1EEF8", "#4D4568", "#988ACF"), "soft", "dock", 600, 1.0),
}


def _look(m, c, radius, nav, weight, scale):
    p, s, a, bg, su, ink, ln, ter, dbg, dsu, dink, dln, dp = c
    return {"primary": p, "secondary": s, "accent": a, **({"tertiary": ter} if m == "social" else {}), "bg": bg, "surface": su, "ink": ink, "navStyle": nav, "radius": radius, "density": "comfy", "border": ln,
            "type": {"headingWeight": weight, "scale": scale}, "dark": {"bg": dbg, "surface": dsu, "card": dsu, "ink": dink, "border": dln, "primary": dp}}


NAMES = tuple(ROWS)
LOOKS = {n: {"social": _look("social", a, *rest), "chat": _look("chat", b, *rest)} for n, (a, b, *rest) in ROWS.items()}
PARTS = ("bar", "feed", "profile", "chats")      # each can be taken from another of the eleven

# What mobile/src/theme/eleven.ts draws behind text in a fixed colour (glass = as it looks over its ground): (light, dark). An admin's text colours must be readable here too.
GROUNDS = {
    "frontrow": {"social": [("#EEF1FF", "#161D52")], "chat": [("#CDF1E3", "#0B3D33")]},
    "monsoon": {"social": [("#E5F1EF", "#133643"), ("#BFDCD8", "#103440")], "chat": [("#E9F3F2", "#1F2147"), ("#BFDCD8", "#103440")]},
    "raga": {"social": [("#EEE6EE", "#301527")], "chat": [("#EEE6EE", "#301527")]},
    "intheloop": {"social": [("#F4FBFF", "#0E2F66")], "chat": [("#F5F2FC", "#2B2150")]},
    "yours": {"social": [("#FFFFFF", "#1A3022")], "chat": [("#FFFFFF", "#20232F")]},
    "atrium": {"social": [("#DCE6EC", "#15222C")], "chat": [("#DCE6EC", "#15222C")]},
    # the earlier ones with their own ground (mobile/src/theme/designLook.ts)
    "stage": {m: [("#EEF1FB", "#1A0F22")] for m in ("social", "chat")},
    "aura": {m: [("#E4EAFF", "#302342")] for m in ("social", "chat")},
    "midnight": {m: [("#EEF1FA", "#0B1022")] for m in ("social", "chat")},
}
