"""Scores how well each text answers the question (free bge-reranker-v2-m3). stdin {q, texts}; prints scores. Called by app.meaning_search.closeness."""
import json, sys
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
d = json.loads(sys.stdin.buffer.read()); tok = AutoTokenizer.from_pretrained(sys.argv[1], local_files_only=True); net = AutoModelForSequenceClassification.from_pretrained(sys.argv[1], local_files_only=True).eval()
b = tok([[d["q"], x] for x in d["texts"]], padding=True, truncation=True, max_length=256, return_tensors="pt")
with torch.no_grad(): print(json.dumps(net(**b).logits.view(-1).float().tolist()))
