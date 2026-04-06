"""
Fixed Cleft Lip Predictor Module
CRITICAL: Uses same normalization as training
"""

import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
import io
from typing import Dict, Union, List
import numpy as np


class ImagePredictor:
    def __init__(self, model_path: str):
        self.device = torch.device("cpu")
        self.model = self._load_model(model_path)
        self.classes = ['cleft', 'normal', 'not_ultrasound']
        # ImageNet normalization
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
        # Specialized thresholds for better cleft detection
        self.class_thresholds = {
            'cleft': 0.3,  # Lower threshold for cleft detection
            'normal': 0.5,
            'not_ultrasound': 0.5
        }

    def _load_model(self, model_path: str):
        model = models.mobilenet_v2(weights=None)
        model.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(model.last_channel, 3)  # 3 classes
        )
        model.load_state_dict(torch.load(model_path, map_location=self.device)['model_state_dict'])
        model.eval()
        return model
    
    def _preprocess_image(self, image_bytes: bytes) -> torch.Tensor:
        """
        Preprocess image bytes for model input
        
        Args:
            image_bytes: Raw image bytes
            
        Returns:
            Preprocessed image tensor
        """
        try:
            # Open image from bytes
            image = Image.open(io.BytesIO(image_bytes))
            
            # Convert to RGB if necessary
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            # Apply transforms
            image_tensor = self.transform(image)
            
            # Add batch dimension
            image_tensor = image_tensor.unsqueeze(0)
            
            return image_tensor.to(self.device)
            
        except Exception as e:
            raise ValueError(f"Failed to preprocess image: {str(e)}")
    
    def predict(self, image_bytes: bytes) -> Dict[str, Union[str, float]]:
        """
        Make prediction on an image
        
        Args:
            image_bytes: Raw image bytes
            
        Returns:
            Dictionary containing:
                - predicted_class: str
                - confidence: float (percentage)
                - probabilities: dict of all class probabilities
        """
        try:
            # Preprocess image
            image_tensor = self._preprocess_image(image_bytes)
            
            # Make prediction
            with torch.no_grad():
                outputs = self.model(image_tensor)
                probabilities = torch.nn.functional.softmax(outputs, dim=1)
                confidence, predicted = torch.max(probabilities, 1)
            
            # Get predicted class and confidence
            predicted_class = self.classes[predicted.item()]
            confidence_percent = confidence.item() * 100
            
            # Get all class probabilities
            all_probabilities = {
                self.classes[i]: float(probabilities[0][i].item() * 100)
                for i in range(len(self.classes))
            }
            
            # Debug output
            print(f"\n🔍 Prediction Results:")
            print(f"   Predicted: {predicted_class}")
            print(f"   Confidence: {confidence_percent:.2f}%")
            print(f"   All probabilities:")
            for class_name, prob in all_probabilities.items():
                print(f"     - {class_name}: {prob:.2f}%")
            
            return {
                'predicted_class': predicted_class,
                'confidence': round(confidence_percent, 2),
                'probabilities': {cls: float(prob) for cls, prob in all_probabilities.items()}
            }
            
        except Exception as e:
            print(f"❌ Prediction failed: {str(e)}")
            import traceback
            traceback.print_exc()
            raise RuntimeError(f"Prediction failed: {str(e)}")
    
    def predict_from_path(self, image_path: str) -> Dict[str, Union[str, float]]:
        """
        Make prediction from an image file path
        
        Args:
            image_path: Path to image file
            
        Returns:
            Dictionary with prediction results
        """
        try:
            with open(image_path, 'rb') as f:
                image_bytes = f.read()
            return self.predict(image_bytes)
        except Exception as e:
            raise RuntimeError(f"Failed to predict from path: {str(e)}")
    
    def get_model_info(self) -> Dict[str, Union[str, float, int, List[str]]]:
        """
        Get information about the loaded model
        
        Returns:
            Dictionary with model information
        """
        return {
            'model_path': 'cleft_lip_model_best.pth',
            'device': self.device,
            'classes': self.classes,
            'num_classes': len(self.classes),
            'model_type': type(self.model).__name__
        }


# Example usage and testing
if __name__ == "__main__":
    import sys
    
    # Test the predictor
    if len(sys.argv) < 3:
        print("Usage: python predictor.py <model_path> <image_path>")
        print("Example: python predictor.py cleft_lip_model_best.pth test_image.jpg")
        sys.exit(1)
    
    model_path = sys.argv[1]
    image_path = sys.argv[2]
    
    try:
        # Initialize predictor
        print(f"Loading model from: {model_path}")
        predictor = ImagePredictor(model_path)
        
        # Get model info
        print("\n" + "="*60)
        print("MODEL INFORMATION")
        print("="*60)
        info = predictor.get_model_info()
        for key, value in info.items():
            print(f"  {key}: {value}")
        
        # Make prediction
        print(f"\n" + "="*60)
        print(f"MAKING PREDICTION")
        print("="*60)
        print(f"Image: {image_path}")
        
        result = predictor.predict_from_path(image_path)
        
        print("\n" + "="*60)
        print("FINAL RESULT")
        print("="*60)
        print(f"Predicted Class: {result['predicted_class']}")
        print(f"Confidence: {result['confidence']:.2f}%")
        print("\nAll Class Probabilities:")
        for class_name, prob in result['probabilities'].items():
            print(f"  {class_name}: {prob:.2f}%")
        print("="*60)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)