"""
Smart Router Tool

This module provides a unified MCP tool that routes queries to the appropriate
technology-specific tools. The LLM agent decides which technology to use based
on the query context and tool description.
"""

import logging
from typing import Any, Dict, List, Optional, Union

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
        from src.application.application_global_alert_config import ApplicationGlobalAlertMCPTools
        from src.infrastructure.infrastructure_metrics import InfrastructureMetricsMCPTools
        
        self.app_call_group_client = ApplicationCallGroupMCPTools(read_token, base_url)
        self.app_alert_config_client = ApplicationGlobalAlertMCPTools(read_token, base_url)
        self.infra_metrics_client = InfrastructureMetricsMCPTools(read_token, base_url)
        
        logger.info("Smart Router initialized with Application and Infrastructure tools")

    @register_as_tool(
        title="Manage Instana Resources (Smart Router)",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False)
    )
    async def manage_instana_resources(
        self,
        resource_type: str,
        operation: str,
        params: Optional[Dict[str, Any]] = None,
        ctx=None
    ) -> Dict[str, Any]:
        """
        ⚠️ UNIFIED INSTANA RESOURCE MANAGER ⚠️
        
        This is the ONLY tool you should use for managing Instana resources (metrics, alerts, configs).
        
        🤖 YOU (the LLM agent) decide which resource type and operation based on the user's query:
        
        Resource Types:
        - "metrics": For querying application or infrastructure metrics
        - "alert_config": For managing Global Application Alert Configurations
        
        For METRICS (resource_type="metrics"):
            - operation: "application" or "infrastructure"
            - params: {query, time_frame, metrics, tag_filter_expression, group, order, pagination, include_internal, include_synthetic}
        
        For ALERT_CONFIG (resource_type="alert_config"):
            - operation: find_active, find_versions, find, create, update, delete, enable, disable, restore
            - params: {application_id, id, alert_ids, valid_on, created, payload}
        
        Args:
            resource_type: (REQUIRED) "metrics" or "alert_config"
            operation: (REQUIRED) Specific operation for the resource type
            params: (OPTIONAL) Dictionary containing operation-specific parameters
            ctx: MCP context (internal use)
        
        Returns:
            Dictionary with results from the appropriate tool
        
        Examples:
            # Query metrics
            resource_type="metrics", operation="application", params={"query": "show me error rates"}
            
            # Find active alert configs
            resource_type="alert_config", operation="find_active", params={"application_id": "app123"}
            
            # Create alert config
            resource_type="alert_config", operation="create", params={"payload": {...}}
            
            # Enable alert config
            resource_type="alert_config", operation="enable", params={"id": "config123"}
        """
        try:
            logger.info(f"Smart Router received: resource_type={resource_type}, operation={operation}")
            
            # Initialize params if not provided
            if params is None:
                params = {}
            
            # Validate resource_type
            if resource_type not in ["metrics", "alert_config"]:
                return {
                    "error": f"Invalid resource_type '{resource_type}'. Must be 'metrics' or 'alert_config'",
                    "suggestion": "Choose 'metrics' for querying data or 'alert_config' for managing alert configurations"
                }
            
            # Route to the appropriate resource handler
            if resource_type == "metrics":
                return await self._handle_metrics(operation, params, ctx)
            elif resource_type == "alert_config":
                return await self._handle_alert_config(operation, params, ctx)
            else:
                return {
                    "error": f"Unsupported resource_type: {resource_type}",
                    "supported_types": ["metrics", "alert_config"]
                }
            
        except Exception as e:
            logger.error(f"Error in smart router: {e}", exc_info=True)
            return {
                "error": f"Smart router error: {str(e)}",
                "resource_type": resource_type,
                "operation": operation
            }

    async def _handle_metrics(
        self,
        operation: str,
        params: Dict[str, Any],
        ctx
    ) -> Dict[str, Any]:
        """Handle metrics queries (application or infrastructure)."""
        if operation not in ["application", "infrastructure"]:
            return {
                "error": f"Invalid operation '{operation}' for metrics",
                "valid_operations": ["application", "infrastructure"]
            }
        
        # Extract parameters
        query = params.get("query", "")
        time_frame = params.get("time_frame")
        metrics = params.get("metrics")
        tag_filter_expression = params.get("tag_filter_expression")
        group = params.get("group")
        order = params.get("order")
        pagination = params.get("pagination")
        include_internal = params.get("include_internal")
        include_synthetic = params.get("include_synthetic")
        
        # Use the existing metrics routing logic
        result = await self._execute_technology(
            operation, query, time_frame, metrics,
            tag_filter_expression, group, order, pagination,
            include_internal, include_synthetic, ctx
        )
        
        return {
            "resource_type": "metrics",
            "technology": operation,
            "query": query,
            "results": result
        }

    async def _handle_alert_config(
        self,
        operation: str,
        params: Dict[str, Any],
        ctx
    ) -> Dict[str, Any]:
        """Handle Global Application Alert Config operations."""
        valid_operations = [
            "find_active", "find_versions", "find", "create", "update",
            "delete", "enable", "disable", "restore"
        ]
        
        if operation not in valid_operations:
            return {
                "error": f"Invalid operation '{operation}' for alert_config",
                "valid_operations": valid_operations
            }
        
        # Extract parameters
        application_id = params.get("application_id")
        id = params.get("id")
        alert_ids = params.get("alert_ids")
        valid_on = params.get("valid_on")
        created = params.get("created")
        payload = params.get("payload")
        
        # Route to the alert config client
        result = await self.app_alert_config_client.execute_alert_config_operation(
            operation=operation,
            application_id=application_id,
            id=id,
            alert_ids=alert_ids,
            valid_on=valid_on,
            created=created,
            payload=payload,
            ctx=ctx
        )
        
        return {
            "resource_type": "alert_config",
            "operation": operation,
            "results": result
        }

    # Keep the old method for backward compatibility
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

