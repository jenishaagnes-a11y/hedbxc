import torch
import torch.nn as nn
import torchvision.transforms as transforms
import aiohttp
from io import BytesIO
from PIL import Image

# Define a standard CNN architecture for Deepfake Detection
class SimpleDeepfakeCNN(nn.Module):
    def __init__(self):
        super(SimpleDeepfakeCNN, self).__init__()
        # Convolutional layers
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),
            
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),
            
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2)
        )
        # Fully connected layers (assuming 224x224 input image)
        self.classifier = nn.Sequential(
            nn.Linear(128 * 28 * 28, 512),
            nn.ReLU(),
            nn.Dropout(0.5),
            nn.Linear(512, 2) # Output: 2 classes (Fake vs Real)
        )

    def forward(self, x):
        x = self.features(x)
        x = x.view(x.size(0), -1) # Flatten
        x = self.classifier(x)
        return x

class DeepfakeDetector:
    def __init__(self):
        print("Initializing CNN approach...")
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = SimpleDeepfakeCNN().to(self.device)
        self.model.eval()
        
        # NOTE: For production, you must load a trained .pth checkpoint:
        # self.model.load_state_dict(torch.load("cnn_weights.pth"))
        print("\n[!] IMPORTANT: CNN loaded with untrained initialized weights.")
        print("[!] For real usage, please supply a trained .pth checkpoint file.\n")
        
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    async def fetch_image(self, url: str) -> Image.Image:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                response.raise_for_status()
                data = await response.read()
                return Image.open(BytesIO(data)).convert("RGB")

    async def predict(self, url: str):
        try:
            image = await self.fetch_image(url)
            input_tensor = self.transform(image).unsqueeze(0).to(self.device)
            
            with torch.no_grad():
                outputs = self.model(input_tensor)
                
            probs = torch.nn.functional.softmax(outputs, dim=-1)[0]
            confidence, predicted_class_idx = torch.max(probs, dim=-1)
            
            # Map index to fake/real (Assuming Index 0: Fake, Index 1: Real)
            is_fake = predicted_class_idx.item() == 0
            conf_val = confidence.item() * 100
            
            verdict = "fake" if is_fake else "real"
            
            if 40 <= conf_val <= 60:
                verdict = "suspicious"
                
            reasons = []
            if verdict == "fake":
                reasons.append("CNN detected manipulation patterns")
            elif verdict == "suspicious":
                reasons.append("CNN model uncertain about image authenticity")
            else:
                reasons.append("CNN confirms image features align with realistic constraints")

            return {
                "verdict": verdict,
                "confidence": round(conf_val, 1),
                "reasons": reasons
            }
        except Exception as e:
            print(f"Error processing image {url}: {e}")
            return {"verdict": "suspicious", "confidence": 0, "reasons": ["Network or image parsing error"]}

# Singleton initialization
detector_instance = None

def get_detector():
    global detector_instance
    if detector_instance is None:
        detector_instance = DeepfakeDetector()
    return detector_instance
