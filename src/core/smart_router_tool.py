"""
Smart Router Tool

This module provides a unified MCP tool that automatically routes queries
to the appropriate technology-specific tools based on content analysis.
"""

import logging
from typing import Any, Dict, Optional

from mcp.types import ToolAnnotations

from src.core.multi_tech_router import get_router
from src.core.utils import BaseInstanaClient, register_as_tool

logger = logging.getLogger(__name__)


class SmartRouterMCPTool(BaseInstanaClient):
    """
    Smart router that automatically detects query intent and routes to
    appropriate Application Metrics or Infrastructure Metrics tools.
    """

    def __init__(self, read_token: str, base_url: str):
        """Initialize the Smart Router MCP tool."""
        super().__init__(read_token=read_token, base_url=base_url)
        self.router = get_router()  # Uses default threshold of 0.15
        
        # Initialize the actual tool clients
        from src.application.application_call_group import ApplicationCallGroupMCPTools
        from src.infrastructure.infrastructure_metrics import InfrastructureMetricsMCPTools
        
        self.app_call_group_client = ApplicationCallGroupMCPTools(read_token, base_url)
        self.infra_metrics_client = InfrastructureMetricsMCPTools(read_token, base_url)
        
        logger.info("Smart Router initialized with Application Call Group and Infrastructure Metrics tools")

    @register_as_tool(
        title="Query Instana Metrics (Smart Router)",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False)
    )
    async def query_instana_metrics(
        self,
        query: str,
        time_frame: Optional[Dict[str, int]] = None,
        metrics: Optional[list] = None,
        tag_filter_expression: Optional[Dict[str, Any]] = None,
        group: Optional[Dict[str, str]] = None,
        order: Optional[Dict[str, str]] = None,
        pagination: Optional[Dict[str, int]] = None,
        include_internal: Optional[bool] = None,
        include_synthetic: Optional[bool] = None,
        ctx=None
    ) -> Dict[str, Any]:
        """
        ⚠️ EXCLUSIVE METRICS TOOL ⚠️
        
        This is the ONLY tool you should use for ANY metrics query. DO NOT use catalog, resources, or other tools for metrics.
        
        Use this tool for:
        ✅ Application call metrics (calls, latency, errors grouped by service, endpoint, etc.)
        ✅ Infrastructure metrics (CPU, memory, disk, network)
        ✅ ANY query containing words: metrics, calls, latency, errors, CPU, memory, performance
        
        This tool automatically:
        - Detects if you're asking about application or infrastructure metrics
        - Routes to the appropriate tool (application call group or infrastructure metrics)
        - Requests missing required parameters through conversational prompts
        - Supports filtering by application name, service name, endpoint, etc.
        
        USAGE - Provide parameters based on what you need:
        
        Args:
            query: (REQUIRED) Natural language description of what metrics you want
            
            time_frame: (OPTIONAL) Time range for metrics
                Example: {"windowSize": 3600000, "to": 1765996200000}
            
            metrics: (OPTIONAL) Specific metrics to retrieve
                For Application: [{"metric": "calls", "aggregation": "SUM"}, {"metric": "latency", "aggregation": "MEAN"}]
                For Infrastructure: ["cpu.used", "memory.used"]
            
            tag_filter_expression: (OPTIONAL) Filter by tags (for application metrics)
                Example: {"type": "TAG_FILTER", "name": "application.name", "operator": "EQUALS", "entity": "DESTINATION", "value": "MCP_TEST_DEMO"}
            
            group: (OPTIONAL) Grouping configuration (for application metrics)
                Example: {"groupbyTag": "service.name", "groupbyTagEntity": "DESTINATION"}
            
            order: (OPTIONAL) Ordering configuration (for application metrics)
                Example: {"by": "calls", "direction": "DESC"}
            
            pagination: (OPTIONAL) Pagination configuration (for application metrics)
                Example: {"retrievalSize": 20}
            
            include_internal: (OPTIONAL) Include internal calls (for application metrics, default: False)
            include_synthetic: (OPTIONAL) Include synthetic calls (for application metrics, default: False)
            
            ctx: MCP context (internal use)
        
        Returns:
            If parameters are missing:
                Elicitation request asking for required parameters with examples
            
            If parameters are complete:
                Dictionary with metrics data (application call groups or infrastructure metrics)
        
        💡 TIP: Start with a simple query and the tool will guide you through providing any missing details.
        """
        try:
            logger.info(f"Smart Router received query: {query}")
            
            # Step 1: Route the query
            routing = self.router.route_query(query)
            logger.info(f"Routing decision: {self.router.format_routing_result(routing)}")
            
            # Step 2: Handle routing errors
            if routing["mode"] == "error":
                return {
                    "error": routing["error"],
                    "routing_info": routing,
                    "suggestion": "Please provide a query related to application or infrastructure metrics"
                }
            
            # Step 3: Execute based on routing mode
            if routing["mode"] == "single":
                # Single technology - route to appropriate tool
                tech_name = routing["primary"]
                logger.info(f"Routing to single technology: {tech_name}")
                
                result = await self._execute_single_tech(
                    tech_name, query, time_frame, metrics,
                    tag_filter_expression, group, order, pagination,
                    include_internal, include_synthetic, ctx
                )
                
                return {
                    "mode": "single",
                    "routing_info": {
                        "primary": tech_name,
                        "confidence": routing["technologies"][0].confidence,
                        "detected_technologies": [
                            {"name": t.name, "confidence": t.confidence}
                            for t in routing["technologies"]
                        ]
                    },
                    "results": result
                }
            
            elif routing["mode"] == "multi":
                if routing["fan_out"]:
                    # Fan-out to multiple technologies
                    logger.info(f"Fan-out enabled - executing {len(routing['technologies'])} tools")
                    
                    results = []
                    for tech in routing["technologies"]:
                        logger.info(f"Executing: {tech.name} (confidence: {tech.confidence})")
                        result = await self._execute_single_tech(
                            tech.name, query, time_frame, metrics,
                            tag_filter_expression, group, order, pagination,
                            include_internal, include_synthetic, ctx
                        )
                        results.append({
                            "technology": tech.name,
                            "confidence": tech.confidence,
                            "data": result
                        })
                    
                    return {
                        "mode": "multi_fanout",
                        "routing_info": {
                            "technologies": [
                                {"name": t.name, "confidence": t.confidence}
                                for t in routing["technologies"]
                            ],
                            "fan_out": True
                        },
                        "results": results
                    }
                else:
                    # Use primary technology only
                    tech_name = routing["primary"]
                    logger.info(f"Multi-tech detected but using primary: {tech_name}")
                    
                    result = await self._execute_single_tech(
                        tech_name, query, time_frame, metrics,
                        tag_filter_expression, group, order, pagination,
                        include_internal, include_synthetic, ctx
                    )
                    
                    return {
                        "mode": "multi_primary",
                        "routing_info": {
                            "primary": tech_name,
                            "confidence": routing["technologies"][0].confidence,
                            "detected_technologies": [
                                {"name": t.name, "confidence": t.confidence}
                                for t in routing["technologies"]
                            ],
                            "note": "Multiple technologies detected but using primary based on confidence"
                        },
                        "results": result
                    }
            
            return {
                "error": "Unknown routing mode",
                "routing_info": routing
            }
            
        except Exception as e:
            logger.error(f"Error in smart router: {e}", exc_info=True)
            return {
                "error": f"Smart router error: {str(e)}",
                "query": query
            }

    async def _execute_single_tech(
        self,
        tech_name: str,
        query: str,
        time_frame: Optional[Dict[str, int]],
        metrics: Optional[list],
        tag_filter_expression: Optional[Dict[str, Any]],
        group: Optional[Dict[str, str]],
        order: Optional[Dict[str, str]],
        pagination: Optional[Dict[str, int]],
        include_internal: Optional[bool],
        include_synthetic: Optional[bool],
        ctx
    ) -> Dict[str, Any]:
        """
        Execute a query for application call group or infrastructure metrics.
        
        Args:
            tech_name: Technology name (ApplicationMetrics or InfrastructureMetrics)
            query: Natural language query
            time_frame: Time range for metrics
            metrics: List of metrics to retrieve
            tag_filter_expression: Filter by tags (for application)
            group: Grouping configuration (for application)
            order: Ordering configuration (for application)
            pagination: Pagination configuration (for application)
            include_internal: Include internal calls (for application)
            include_synthetic: Include synthetic calls (for application)
            ctx: MCP context
        
        Returns:
            Result from the appropriate tool
        """
        try:
            if tech_name == "ApplicationMetrics":
                # Route to Application Call Group Metrics
                logger.debug("Executing Application Call Group Metrics tool")
                
                # Pass all parameters to the tool - let it handle elicitation
                result = await self.app_call_group_client.get_grouped_calls_metrics(
                    metrics=metrics,
                    time_frame=time_frame,
                    group=group,
                    tag_filter_expression=tag_filter_expression,
                    include_internal=include_internal,
                    include_synthetic=include_synthetic,
                    order=order,
                    pagination=pagination,
                    ctx=ctx
                )
                
                return {
                    "technology": "ApplicationMetrics",
                    "tool": "get_grouped_calls_metrics",
                    "data": result
                }
            
            elif tech_name == "InfrastructureMetrics":
                # Route to Infrastructure Metrics
                logger.debug("Executing Infrastructure Metrics tool")
                
                # For infrastructure, we don't use the call group parameters
                # Extract snapshot_ids, plugin, query_filter from tag_filter_expression if needed
                snapshot_ids = None
                plugin = None
                query_filter = None
                
                # Pass parameters to infrastructure metrics tool
                result = await self.infra_metrics_client.get_infrastructure_metrics(
                    metrics=metrics,
                    time_frame=time_frame,
                    snapshot_ids=snapshot_ids,
                    plugin=plugin,
                    query=query_filter,
                    ctx=ctx
                )
                
                return {
                    "technology": "InfrastructureMetrics",
                    "tool": "get_infrastructure_metrics",
                    "data": result
                }
            
            else:
                return {
                    "error": f"Unknown technology: {tech_name}",
                    "supported_technologies": ["ApplicationMetrics", "InfrastructureMetrics"]
                }
                
        except Exception as e:
            logger.error(f"Error executing {tech_name}: {e}", exc_info=True)
            return {
                "error": f"Error executing {tech_name}: {str(e)}",
                "technology": tech_name
            }

