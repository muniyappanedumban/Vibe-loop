"""Scores how close each text is in meaning to the query (free multilingual-e5-small). stdin {q, texts}; prints scores. Called by app.meaning_search."""
import json, sys
import torch
from transformers import AutoModel, AutoTokenizer
d = json.loads(sys.stdin.buffer.read()); tok = AutoTokenizer.from_pretrained(sys.argv[1]); net = AutoModel.from_pretrained(sys.argv[1]).eval()
def vec(xs):
    b = tok(xs, padding=True, truncation=True, max_length=128, return_tensors="pt")
    with torch.no_grad(): h = net(**b).last_hidden_state
    m = b["attention_mask"].unsqueeze(-1); v = (h * m).sum(1) / m.sum(1); return torch.nn.functional.normalize(v, dim=-1)
q = vec(["query: " + d["q"]]); t = vec(["passage: " + x for x in d["texts"]])
print(json.dumps((t @ q.T).squeeze(-1).tolist()))
