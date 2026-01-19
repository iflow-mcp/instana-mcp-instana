"""
Smart Router Tool

This module provides a unified MCP tool that routes queries to the appropriate
technology-specific tools. The LLM agent decides which technology to use based
on the query context and tool description.
"""

import logging
from typing import Any, Dict, Optional

from mcp.types import ToolAnnotations

from src.core.utils import BaseInstanaClient, register_as_tool

logger = logging.getLogger(__name__)


class SmartRouterMCPTool(BaseInstanaClient):
    """
    Smart router that routes queries to Application Metrics or Infrastructure Metrics tools.
    The LLM agent determines the appropriate technology based on query understanding.
    """

    def __init__(self, read_token: str, base_url: str):
        """Initialize the Smart Router MCP tool."""
        super().__init__(read_token=read_token, base_url=base_url)
        
        # Initialize the actual tool clients
        from src.application.application_call_group import ApplicationCallGroupMCPTools
        from src.infrastructure.infrastructure_metrics import InfrastructureMetricsMCPTools
        
        self.app_call_group_client = ApplicationCallGroupMCPTools(read_token, base_url)
        self.infra_metrics_client = InfrastructureMetricsMCPTools(read_token, base_url)
        
        logger.info("Smart Router initialized with Application and Infrastructure tools")

    @register_as_tool(
        title="Query Instana Metrics (Smart Router)",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False)
    )
    async def query_instana_metrics(
        self,
        technology: str,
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
        
        🤖 YOU (the LLM agent) decide which technology to use based on the user's query:
        - Use "application" for: application calls, services, endpoints, latency, error rates, call metrics
        - Use "infrastructure" for: CPU, memory, disk, network, host metrics, Kubernetes metrics
        
        This tool routes to the appropriate underlying tool based on YOUR technology choice.
        
        Args:
            technology: (REQUIRED) Choose "application" or "infrastructure" based on the query
                - "application": For application call metrics (calls, latency, errors by service/endpoint)
                - "infrastructure": For infrastructure metrics (CPU, memory, disk, network)
            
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
            Dictionary with metrics data from the appropriate tool
        
        💡 TIP: Analyze the user's query to determine if they're asking about application or infrastructure metrics, then set the technology parameter accordingly.
        """
        try:
            logger.info(f"Smart Router received query: {query} | Technology: {technology}")
            
            # Validate technology parameter
            if technology not in ["application", "infrastructure"]:
                return {
                    "error": f"Invalid technology '{technology}'. Must be 'application' or 'infrastructure'",
                    "query": query,
                    "suggestion": "Analyze the query and choose the appropriate technology"
                }
            
            # Route to the appropriate tool based on LLM's technology choice
            result = await self._execute_technology(
                technology, query, time_frame, metrics,
                tag_filter_expression, group, order, pagination,
                include_internal, include_synthetic, ctx
            )
            
            return {
                "technology": technology,
                "query": query,
                "results": result
            }
            
        except Exception as e:
            logger.error(f"Error in smart router: {e}", exc_info=True)
            return {
                "error": f"Smart router error: {str(e)}",
                "query": query,
                "technology": technology
            }

    async def _execute_technology(
        self,
        technology: str,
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
        Execute a query for the specified technology.
        
        Args:
            technology: "application" or "infrastructure"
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
            if technology == "application":
                # Route to Application Call Group Metrics
                logger.info("Routing to Application Call Group Metrics")
                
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
                
                return result
            
            elif technology == "infrastructure":
                # Route to Infrastructure Metrics
                logger.info("Routing to Infrastructure Metrics")
                
                # For infrastructure, we don't use the call group parameters
                snapshot_ids = None
                plugin = None
                query_filter = None
                
                result = await self.infra_metrics_client.get_infrastructure_metrics(
                    metrics=metrics,
                    time_frame=time_frame,
                    snapshot_ids=snapshot_ids,
                    plugin=plugin,
                    query=query_filter,
                    ctx=ctx
                )
                
                return result
            
            else:
                return {
                    "error": f"Invalid technology: {technology}",
                    "supported_technologies": ["application", "infrastructure"]
                }
                
        except Exception as e:
            logger.error(f"Error executing {technology}: {e}", exc_info=True)
            return {
                "error": f"Error executing {technology}: {str(e)}",
                "technology": technology
            }

