from diffusers import DiffusionPipeline

pipe = DiffusionPipeline.from_pretrained("nitrosocke/Ghibli-Diffusion")

prompt = "Astronaut in a jungle, cold color palette, muted colors, detailed, 8k"
image = pipe(prompt).images[0]
import uuid

# Generate a unique filename using UUID
filename = f"{uuid.uuid4()}.png"
image.save(filename)
