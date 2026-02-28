from transformers import T5Tokenizer, T5ForConditionalGeneration
import torch
import coremltools as ct

model_name = "prithivida/grammar_error_correcter_v1"
model = T5ForConditionalGeneration.from_pretrained(model_name)
tokenizer = T5Tokenizer.from_pretrained(model_name)

input_text = "fix: this are wrong sentence."
inputs = tokenizer(input_text, return_tensors="pt")

traced_model = torch.jit.trace(model, (inputs["input_ids"], inputs["attention_mask"]))

mlmodel = ct.convert(
    traced_model,
    inputs=[
        ct.TensorType(name="input_ids", shape=inputs["input_ids"].shape),
        ct.TensorType(name="attention_mask", shape=inputs["attention_mask"].shape),
    ],
    convert_to="mlprogram"
)

mlmodel.save("T5SmallRephraser.mlmodel")
