import torch
import coremltools as ct
from transformers import GPT2LMHeadModel, GPT2Tokenizer

# Load raw model (not AutoModel!)
model = GPT2LMHeadModel.from_pretrained("distilgpt2")
tokenizer = GPT2Tokenizer.from_pretrained("distilgpt2")
model.eval()

# Wrap model and disable cache to avoid tuple outputs
class GPT2Wrapper(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids):
        return self.model(input_ids=input_ids, use_cache=False).logits

wrapped = GPT2Wrapper(model)

# Dummy input
inputs = tokenizer("Fix this journal entry:\nI feel lik yesterday was...", return_tensors="pt")
input_ids = inputs["input_ids"]

# Trace (not script)
traced = torch.jit.trace(wrapped, (input_ids,))

# Convert to CoreML
mlmodel = ct.convert(
    traced,
    convert_to="mlprogram",
    inputs=[ct.TensorType(name="input_ids", shape=input_ids.shape)],
    compute_units=ct.ComputeUnit.CPU_AND_NE,
)

mlmodel.save("distilgpt2.mlpackage")
print("✅ Model saved to distilgpt2.mlpackage")
