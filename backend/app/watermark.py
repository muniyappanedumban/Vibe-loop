"""One watermark service (owner spec 28 Nov §5). Paid files (#174) and Glow media downloads use the same label.

The label is a visible overlay text the app draws (and the render worker burns in once §4 variants land). It
discourages re-sharing; it cannot stop a determined copier, and the app says so. Never contains private data:
public handles + a short reference only."""

# False until the §4 render worker produces burned-in derivatives (vibeloop1 #339). While False, the "watermark"
# is only a label the app draws, so a watermark-free unlock would sell the same file: its SKU cannot go live.
BURNED_IN = True  # §4 (vlq #339): media_variants burns the label into a copy; downloads refuse watermark-free until that copy exists

NOTE = "Shown on the file to discourage re-sharing; it can't stop a determined copier."

def label(author_handle: str, viewer_handle: str, ref: str) -> str:
    return f"{author_handle} · VibeLoop · saved by {viewer_handle} · {ref}"[:120]
