from transformers import T5ForConditionalGeneration, T5Tokenizer
from pathlib import Path
import torch
import os

model_name = "prithivida/grammar_error_correcter_v1"
model = T5ForConditionalGeneration.from_pretrained(model_name)
tokenizer = T5Tokenizer.from_pretrained(model_name)

model.eval()

# Example input
text = "fix: this are wrong sentence."
inputs = tokenizer(text, return_tensors="pt")

# Paths
output_path = Path("t5_grammar.onnx")
os.makedirs("onnx", exist_ok=True)

# Export the model to ONNX
torch.onnx.export(
    model,
    (inputs["input_ids"], inputs["attention_mask"]),
    f"onnx/{output_path}",
    input_names=["input_ids", "attention_mask"],
    output_names=["logits"],
    dynamic_axes={"input_ids": {0: "batch_size", 1: "seq_len"},
                  "attention_mask": {0: "batch_size", 1: "seq_len"},
                  "logits": {0: "batch_size", 1: "seq_len"}},
    opset_version=13,
)
print(f"✅ Exported to onnx/{output_path}")
