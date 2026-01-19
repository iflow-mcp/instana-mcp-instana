# LLM-Based Technology Routing

## Overview

The smart router has been refactored to use **LLM-based decision making** instead of rule-based confidence calculations. This approach leverages the LLM agent's natural language understanding to determine which technology (application or infrastructure) to route queries to.

## Key Changes

### Before (Rule-Based)
- Used keyword matching with confidence scores
- Complex logic to detect technologies based on word patterns
- Automatic routing based on calculated confidence thresholds
- Multi-technology fan-out based on confidence differences

### After (LLM-Based)
- LLM agent explicitly chooses the technology
- Simple routing based on LLM's decision
- No confidence calculations or keyword matching
- Clear, descriptive tool documentation guides the LLM

## How It Works

### 1. Tool Description
The `query_instana_metrics` tool now includes clear guidance for the LLM:

```python
"""
🤖 YOU (the LLM agent) decide which technology to use based on the user's query:
- Use "application" for: application calls, services, endpoints, latency, error rates, call metrics
- Use "infrastructure" for: CPU, memory, disk, network, host metrics, Kubernetes metrics
"""
```

### 2. Technology Parameter
The LLM must now provide a `technology` parameter:
- `"application"` - Routes to Application Call Group Metrics
- `"infrastructure"` - Routes to Infrastructure Metrics

### 3. Simple Routing
The router validates the technology choice and routes to the appropriate tool:

```python
if technology == "application":
    # Route to application metrics
elif technology == "infrastructure":
    # Route to infrastructure metrics
```

## Benefits

1. **Better Understanding**: LLM's natural language understanding is superior to keyword matching
2. **Simpler Code**: Removed complex confidence calculation logic
3. **More Flexible**: LLM can handle nuanced queries better
4. **Transparent**: Clear decision-making process
5. **Maintainable**: No need to maintain keyword lists

## Example Usage

### User Query
"Show me the latency for all services in the last hour"

### LLM Decision Process
1. Analyzes query: mentions "latency" and "services"
2. Determines this is about application metrics
3. Calls tool with `technology="application"`
4. Router routes to Application Call Group Metrics tool

### User Query
"What's the CPU usage on my Kubernetes nodes?"

### LLM Decision Process
1. Analyzes query: mentions "CPU usage" and "Kubernetes nodes"
2. Determines this is about infrastructure metrics
3. Calls tool with `technology="infrastructure"`
4. Router routes to Infrastructure Metrics tool

## Migration Notes

### Deprecated/Removed Components
- ❌ `MultiTechRouter` class - **DEPRECATED** (marked for removal)
- ❌ `MultiTechRouter.detect_technologies()` - Removed (confidence-based detection)
- ❌ `MultiTechRouter.should_fan_out()` - Removed (fan-out logic)
- ❌ `TechnologyDetection` dataclass - Removed (confidence scores)
- ❌ Keyword matching logic - Removed (TECHNOLOGY_KEYWORDS)
- ❌ Confidence calculation - Removed (all scoring logic)
- ❌ `tests/core/test_multi_tech_router.py` - **DEPRECATED** (tests skipped)

### Updated Components
- ✅ Smart router tool - Simplified to LLM-based routing
- ✅ `query_instana_metrics()` - Now requires `technology` parameter from LLM
- ✅ Underlying technology tools - Unchanged (application_call_group, infrastructure_metrics)

## Future Considerations

1. **Remove MultiTechRouter**: Since we're not using confidence-based routing, the `MultiTechRouter` class can be removed entirely
2. **Direct Tool Exposure**: Consider exposing individual tools directly and letting LLM choose
3. **Tool Descriptions**: Continue improving tool descriptions to guide LLM decisions

## Testing

Tests should now focus on:
- Correct routing based on technology parameter
- Error handling for invalid technology values
- Integration with underlying tools
- LLM's ability to choose correct technology (E2E tests)

## Conclusion

This refactoring aligns with the principle that **the LLM agent is responsible for understanding and routing queries**, not rule-based systems. The smart router now acts as a simple dispatcher based on the LLM's explicit technology choice.