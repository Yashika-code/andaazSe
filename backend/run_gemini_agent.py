from app.config import get_settings
from app.agents.pipeline import RecipeAgentPipeline

settings = get_settings()

pipeline = RecipeAgentPipeline(settings=settings)

segments = [
    {
        "start_time": 0.0,
        "end_time": 5.0,
        "text": "Sabse pehle pan mein thoda sa ghee daalenge.",
        "confidence": None,
    },
    {
        "start_time": 5.0,
        "end_time": 10.0,
        "text": "Ab grated gajar daal kar achhe se mix karenge.",
        "confidence": None,
    },
]

result = pipeline.extract_recipe(
    recipe_id="live-gemini-test",
    segments=segments,
)

print(result.model_dump_json(indent=2))