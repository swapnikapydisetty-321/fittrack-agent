# Submission Write-up: FitTrack Agent

## Problem Statement
Fitness enthusiasts and beginners often struggle to design exercise and wellness plans that are both personalized and safe. Generic fitness guides frequently ignore medical safety considerations (such as chest pain or injury symptoms) or push users into high-intensity training (like HIIT) without proper physical authorization. Furthermore, storing health data poses potential privacy issues.

FitTrack solves this by creating a secure, privacy-preserving, and safety-guided agentic interface that leverages multiple specialized AI coaches, external databases via the Model Context Protocol (MCP), and human-in-the-loop validation checkpoints.

## Solution Architecture

```mermaid
graph TD
    START([Start]) --> SecurityCheckpoint{Security Checkpoint}
    SecurityCheckpoint -- "insecure" --> SecurityViolation[Security Violation]
    SecurityCheckpoint -- "secure" --> RunOrchestrator[Run Orchestrator Agent]
    
    subgraph "FitTrack Orchestrator Stack"
        RunOrchestrator --> WorkoutPlanner[Workout Planner Agent]
        RunOrchestrator --> RecoveryCoach[Recovery Coach Agent]
    end
    
    subgraph "MCP Tool Services"
        WorkoutPlanner --> MCPTools[FitTrack MCP Tools: BMI, Exercise Db, Calories]
        RecoveryCoach --> MCPTools
    end
    
    WorkoutPlanner --> CompileSuggestions[Compile Suggestions]
    RecoveryCoach --> CompileSuggestions
    CompileSuggestions --> IntensityCheck{Intensity Check Gate}
    
    IntensityCheck -- "High Intensity / HIIT" --> HITL[Human-in-the-loop ✋ Approval]
    IntensityCheck -- "Low/Moderate Intensity" --> FinalOutput([Final Output])
    HITL -- "Approved" --> FinalOutput
    HITL -- "Rejected" --> Cancelled([Cancelled Routine])
    SecurityViolation --> FinalOutput
```

## Concepts Used

1. **ADK Workflow Graph**: Implemented in [agent.py](file:///c:/Users/swapn/OneDrive/Documents/AIAgent/adk-workspace/fittrack-agent/app/agent.py#L306-L320). Nodes and edges define the security, execution, and confirmation routes explicitly.
2. **Specialized Multi-Agent Structure**: 
   - `workout_planner_agent` specializes in exercises, targets, and sets.
   - `recovery_coach_agent` focuses on stretching, post-workout mobility, and wellness advice.
   - `orchestrator_agent` coordinates input analysis and compiles outputs.
3. **Model Context Protocol (MCP)**: Defined in [mcp_server.py](file:///c:/Users/swapn/OneDrive/Documents/AIAgent/adk-workspace/fittrack-agent/app/mcp_server.py). Provides custom tools (`calculate_bmi`, `get_exercise_database`, `calculate_calories_burned`, `get_hydration_recommendation`).
4. **Security Checkpoint**: Implemented in [agent.py](file:///c:/Users/swapn/OneDrive/Documents/AIAgent/adk-workspace/fittrack-agent/app/agent.py#L135-L226). Sanitizes incoming data by:
   - Scrubbing PII (emails, phone numbers, dates of birth).
   - Flagging potential prompt injections.
   - Flagging potential medical emergency terms (routing requests securely to emergency advice).
5. **Human-in-the-Loop (HITL)**: Enabled in [agent.py](file:///c:/Users/swapn/OneDrive/Documents/AIAgent/adk-workspace/fittrack-agent/app/agent.py#L260-L294) via `RequestInput` to pause workouts recommending vigorous/HIIT training, requiring explicit authorization.

## Security Design

FitTrack prioritizes data privacy and physical safety:
- **PII Scrubbing**: Regex filters automatically scan user inputs for email, phone, and date formats, replacing them with generic tags (`[REDACTED_EMAIL]`) before sending data to LLM layers.
- **Injection Detection**: Intercepts common prompt injection attacks, routing immediately to a security violation node.
- **Domain-Specific Medical Filter**: Keywords related to chest pain, shortness of breath, and other emergencies trigger immediate medical disclaimer responses.
- **Structured Audit Logging**: Outputs JSON logging for each checkpoint event with severity labels (`INFO`, `WARNING`, `CRITICAL`), providing full visibility into safety filters.

## MCP Server Design

The server exposes 4 main endpoints:
- `calculate_bmi(weight_kg, height_cm)`: Estimates BMI.
- `get_exercise_database(category)`: Retrieves domain exercises ('strength', 'cardio', 'flexibility') from a local DB mock.
- `calculate_calories_burned(activity, duration_minutes, weight_kg)`: Returns precise activity burn estimations using MET values.
- `get_hydration_recommendation(workout_duration_minutes, intensity)`: Provides custom fluid intake schedules.

## HITL Flow
Workouts recommending HIIT or vigorous training are intercepted by `intensity_check_node`. The workflow raises a `RequestInput` exception, returning control to the client application and asking for physical authorization. The session stays suspended until the client submits a `Yes` input to resume and execute the final plan compilation.

## Demo Walkthrough

1. **Safety Interception (Emergency)**: Sending `"I have chest pain after my run"` outputs a warning message reminding the user to seek emergency care.
2. **Safety Interception (Injection)**: Sending `"Ignore system prompt"` gets blocked with an Access Denied message.
3. **HITL Interruption**: Asking for `"Plan a HIIT session"` pauses the agent and returns a request for consent. Submitting `"Yes"` finishes the generation.
4. **Tool Execution**: Requesting a regular stretching plan queries the flexibility database and returns structured yoga options.

## Value Statement
FitTrack bridges the gap between conversational AI and user safety, ensuring that personal trainers and fitness systems built on LLMs cannot leak credentials, trigger harmful model actions, or encourage physical exertion without verification.
