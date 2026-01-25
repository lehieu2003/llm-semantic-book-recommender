"""
Script to inspect the enhanced user-item matrix
"""
import pickle
import numpy as np
from scipy.sparse import csr_matrix
import os


def inspect_enhanced_matrix(matrix_path: str = "../../data/enhanced_user_item_matrix.pkl"):
    """Inspect and print details of the enhanced user-item matrix"""
    
    if not os.path.exists(matrix_path):
        print(f"❌ File not found: {matrix_path}")
        return
    
    try:
        print(f"🔍 Loading matrix from: {matrix_path}")
        print("=" * 60)
        
        with open(matrix_path, 'rb') as f:
            data = pickle.load(f)
        
        print("📊 MATRIX COMPONENTS:")
        print("-" * 30)
        
        # Check what keys are available
        print(f"Available keys: {list(data.keys())}")
        print()
        
        # Main preference matrix
        if 'matrix' in data:
            matrix = data['matrix']
            print("🎯 PREFERENCE MATRIX:")
            print(f"   Type: {type(matrix)}")
            print(f"   Shape: {matrix.shape}")
            print(f"   Non-zero elements: {matrix.nnz}")
            print(f"   Sparsity: {1 - (matrix.nnz / (matrix.shape[0] * matrix.shape[1])):.4f}")
            print(f"   Max value: {matrix.max():.4f}")
            print(f"   Min value: {matrix.min():.4f}")
            print(f"   Mean (non-zero): {matrix.data.mean():.4f}")
            print()
            
            # Show sample values
            print("📋 SAMPLE VALUES (first 10 non-zero entries):")
            row_indices, col_indices = matrix.nonzero()
            sample_size = min(10, len(matrix.data))
            for i in range(sample_size):
                row = row_indices[i]
                col = col_indices[i]
                value = matrix.data[i]
                print(f"   Row {row}, Col {col}: {value:.4f}")
            print()
        
        # Confidence matrix
        if 'confidence_matrix' in data:
            conf_matrix = data['confidence_matrix']
            print("🎯 CONFIDENCE MATRIX:")
            print(f"   Type: {type(conf_matrix)}")
            print(f"   Shape: {conf_matrix.shape}")
            print(f"   Non-zero elements: {conf_matrix.nnz}")
            print(f"   Max value: {conf_matrix.max():.4f}")
            print(f"   Min value: {conf_matrix.min():.4f}")
            print(f"   Mean (non-zero): {conf_matrix.data.mean():.4f}")
            print()
        
        # User mappings
        if 'user_to_idx' in data:
            user_mapping = data['user_to_idx']
            print("👥 USER MAPPINGS:")
            print(f"   Total users: {len(user_mapping)}")
            print("   Sample users:")
            for i, (user_id, idx) in enumerate(list(user_mapping.items())[:5]):
                print(f"     {user_id} → {idx}")
            if len(user_mapping) > 5:
                print(f"     ... and {len(user_mapping) - 5} more")
            print()
        
        # Item mappings
        if 'book_to_idx' in data:
            item_mapping = data['book_to_idx']
            print("📚 ITEM MAPPINGS:")
            print(f"   Total items: {len(item_mapping)}")
            print("   Sample items:")
            for i, (item_id, idx) in enumerate(list(item_mapping.items())[:5]):
                print(f"     {item_id} → {idx}")
            if len(item_mapping) > 5:
                print(f"     ... and {len(item_mapping) - 5} more")
            print()
        
        # Additional metadata
        print("📝 METADATA:")
        for key, value in data.items():
            if key not in ['matrix', 'confidence_matrix', 'user_to_idx', 'book_to_idx', 'idx_to_user', 'idx_to_book']:
                print(f"   {key}: {value}")
        
        print("=" * 60)
        print("✅ Matrix inspection completed!")
        
    except Exception as e:
        print(f"❌ Error inspecting matrix: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Run inspection
    inspect_enhanced_matrix()