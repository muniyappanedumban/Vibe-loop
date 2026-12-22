"""Runs the free food model on one picture from stdin; prints the top dish names as JSON. Called by app.rji_vision.guess_food."""
import io, json, sys
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification
import torch
model_dir, top = sys.argv[1], int(sys.argv[2])
proc = AutoImageProcessor.from_pretrained(model_dir); net = AutoModelForImageClassification.from_pretrained(model_dir).eval()
img = Image.open(io.BytesIO(sys.stdin.buffer.read())).convert("RGB")
with torch.no_grad(): p = net(**proc(images=img, return_tensors="pt")).logits.softmax(-1)[0]
v, i = p.topk(top)
print(json.dumps([{"dish": net.config.id2label[int(k)].replace("_", " "), "sure": float(s)} for s, k in zip(v, i)]))
