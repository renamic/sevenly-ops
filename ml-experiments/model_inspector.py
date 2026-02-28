# model_inspector.py - Run this on your Mac to diagnose the model
import coremltools as ct
import numpy as np

def inspect_model(model_path):
    try:
        print("🔍 Loading model...")
        model = ct.models.MLModel(model_path)
        print("✅ Model loaded successfully!")
        
        # Print model info
        print("\n📋 Model Information:")
        print(f"Specification version: {model.get_spec().specificationVersion}")
        
        # Print inputs
        print("\n📥 Model Inputs:")
        for input_name, input_info in model.get_spec().description.input:
            print(f"  {input_name}: {input_info}")
            
        # Print outputs  
        print("\n📤 Model Outputs:")
        for output_name, output_info in model.get_spec().description.output:
            print(f"  {output_name}: {output_info}")
            
        # Check for common issues
        print("\n🔍 Checking for common issues...")
        
        # Look at the model type
        if model.get_spec().HasField('mlProgram'):
            print("✅ Model is ML Program type (good for Llama)")
            
            # Check operations for type mismatches
            program = model.get_spec().mlProgram
            print(f"📊 Program has {len(program.functions)} functions")
            
            # Look for problematic operations
            for func_name, func in program.functions.items():
                print(f"  Function: {func_name}")
                for i, op in enumerate(func.block_specializations['CoreML5'].operations[:5]):  # First 5 ops
                    print(f"    Op {i}: {op.type}")
                    
        return model
        
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        print(f"Error type: {type(e)}")
        return None

if __name__ == "__main__":
    # Replace with your actual model path
    model_path = "LlamaModel.mlpackage"  
    inspect_model(model_path)
