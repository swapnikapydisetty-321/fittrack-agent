# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from mcp.server.fastmcp import FastMCP

# Create MCP server instance
mcp = FastMCP("FitTrack MCP Server")


@mcp.tool()
def calculate_bmi(weight_kg: float, height_cm: float) -> str:
    """
    Calculates Body Mass Index (BMI) and provides classification.

    Args:
        weight_kg: The user's weight in kilograms.
        height_cm: The user's height in centimeters.
    """
    if weight_kg <= 0 or height_cm <= 0:
        return "Error: Weight and height must be positive values."

    height_m = height_cm / 100.0
    bmi = weight_kg / (height_m * height_m)

    if bmi < 18.5:
        category = "Underweight"
    elif 18.5 <= bmi < 25:
        category = "Normal weight"
    elif 25 <= bmi < 30:
        category = "Overweight"
    else:
        category = "Obese"

    return f"BMI: {bmi:.1f} ({category}). Recommended: Focus on a balanced lifestyle and consult a professional for specific goals."


@mcp.tool()
def get_exercise_database(category: str) -> str:
    """
    Retrieves a list of recommended exercises for a specific category.

    Args:
        category: The fitness category. Choose from: 'strength', 'cardio', 'flexibility'.
    """
    cat = category.strip().lower()

    exercises = {
        "strength": [
            {
                "name": "Squats",
                "target": "Quads, Glutes",
                "sets_reps": "3 sets of 10-12 reps",
                "description": "Lower body strength exercise focusing on thighs and hips.",
            },
            {
                "name": "Push-ups",
                "target": "Chest, Shoulders, Triceps",
                "sets_reps": "3 sets of 8-15 reps",
                "description": "Upper body pressing exercise done on the floor.",
            },
            {
                "name": "Plank",
                "target": "Core, Transverse Abdominis",
                "sets_reps": "3 sets of 30-60 sec hold",
                "description": "Isometric core stability exercise.",
            },
        ],
        "cardio": [
            {
                "name": "Jumping Jacks",
                "target": "Full Body, Cardiorespiratory",
                "sets_reps": "3 sets of 1 minute",
                "description": "Classic aerobic conditioning movement.",
            },
            {
                "name": "High Knees",
                "target": "Hip Flexors, Cardiorespiratory",
                "sets_reps": "3 sets of 45 seconds",
                "description": "Running in place with high knee lift to raise heart rate.",
            },
            {
                "name": "Burpees",
                "target": "Full Body, Cardiovascular",
                "sets_reps": "3 sets of 8-10 reps",
                "description": "High intensity full-body conditioning movement.",
            },
        ],
        "flexibility": [
            {
                "name": "Downward Dog",
                "target": "Hamstrings, Calves, Shoulders",
                "sets_reps": "3 sets of 30 sec hold",
                "description": "Yoga stretch for the entire back chain.",
            },
            {
                "name": "Child's Pose",
                "target": "Lower Back, Shoulders",
                "sets_reps": "2 sets of 1 min hold",
                "description": "Relaxing stretch for lower back decompression.",
            },
            {
                "name": "Cobra Stretch",
                "target": "Abdominals, Lower Back",
                "sets_reps": "3 sets of 20 sec hold",
                "description": "Prone back extension stretch.",
            },
        ],
    }

    if cat not in exercises:
        valid_cats = ", ".join(exercises.keys())
        return f"Unknown category '{category}'. Available categories: {valid_cats}."

    lines = [f"Recommended {cat.capitalize()} Exercises:"]
    for ex in exercises[cat]:
        lines.append(f"- {ex['name']} (Targets: {ex['target']})")
        lines.append(f"  Setup: {ex['sets_reps']}")
        lines.append(f"  Description: {ex['description']}")
    return "\n".join(lines)


@mcp.tool()
def calculate_calories_burned(
    activity: str, duration_minutes: float, weight_kg: float
) -> str:
    """
    Estimates the number of calories burned during a specific physical activity.

    Args:
        activity: The activity. Choose from: 'running', 'cycling', 'swimming', 'weightlifting', 'walking'.
        duration_minutes: The duration of the activity in minutes.
        weight_kg: The user's weight in kilograms.
    """
    act = activity.strip().lower()

    # MET values (Metabolic Equivalent of Task)
    mets = {
        "running": 9.8,  # ~6 mph pace
        "cycling": 7.5,  # moderate effort
        "swimming": 5.8,  # moderate front crawl
        "weightlifting": 3.5,  # light-to-moderate free weights
        "walking": 3.8,  # brisk walk ~3.5 mph
    }

    if act not in mets:
        valid_acts = ", ".join(mets.keys())
        return f"Unknown activity '{activity}'. Supported activities: {valid_acts}."

    if duration_minutes <= 0 or weight_kg <= 0:
        return "Error: Duration and weight must be greater than zero."

    met = mets[act]
    # Calories burned formula: MET * 3.5 * weight_kg / 200 * duration_minutes
    calories = met * 3.5 * weight_kg / 200.0 * duration_minutes
    return f"Estimated calories burned for {duration_minutes} minutes of {act} ({weight_kg}kg): {calories:.0f} kcal."


@mcp.tool()
def get_hydration_recommendation(
    workout_duration_minutes: float, intensity: str
) -> str:
    """
    Provides clear hydration recommendations for workout duration and intensity.

    Args:
        workout_duration_minutes: Estimated duration of the exercise routine.
        intensity: Intensity level. Choose from: 'low', 'moderate', 'high'.
    """
    dur = workout_duration_minutes
    inten = intensity.strip().lower()

    if dur <= 0:
        return "Error: Duration must be a positive number."

    if inten == "high" or dur >= 60:
        recommendation = (
            "Pre-workout: 500ml of water 2 hours before.\n"
            "During: 200-250ml of water or electrolyte sports drink every 15-20 minutes.\n"
            "Post-workout: 500-750ml of fluids with electrolytes to recover water and sodium loss."
        )
    elif inten == "moderate":
        recommendation = (
            "Pre-workout: 350-500ml of water 2 hours before.\n"
            "During: 150-200ml of water every 15-20 minutes.\n"
            "Post-workout: 500ml of water."
        )
    else:  # low intensity
        recommendation = (
            "Pre-workout: 250ml of water.\n"
            "During: Sip water as needed.\n"
            "Post-workout: Rehydrate with 250-500ml of water."
        )

    return (
        f"Hydration Plan for {dur} min of {inten} intensity workout:\n{recommendation}"
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
