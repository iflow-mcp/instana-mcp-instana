"""
Multi-Technology Router Module

This module provides technology detection and routing for multi-label queries.
It can detect multiple technologies in a single query and route accordingly.
"""

import logging
from typing import List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TechnologyDetection:
    """Represents a detected technology with confidence score."""
    name: str
    confidence: float


class MultiTechRouter:
    """Router that can detect and handle multiple technologies in a query."""
    
    # Technology keywords for simple detection
    TECHNOLOGY_KEYWORDS = {
        "ApplicationMetrics": [
            # Basic keywords (most common)
            "application", "app", "service", "endpoint", "call", "calls",
            "error", "errors", "erroneous", "latency", "rate", "metric", "metrics",
            # Specific metric types
            "response time", "average response time", "error rate", "call rate",
            "erroneous rate", "throughput", "performance",
            # Call-related
            "call status", "call type", "call name", "erroneous calls",
            "erroneousCalls", "HTTP calls", "http calls",
            # Synthetic and monitoring
            "synthetic check", "availability/network", "traces",
            # Messaging and handling
            "messaging from", "calls handled by", "response sent by",
            "response handled by",
            # URLs and paths
            "http url", "request url", "call.http.host", "call.http.url",
            # Tags and properties
            "call.is_synthetic", "call.tag.ErrorCode", "call.metric",
            # Entities
            "applications", "services", "endpoints",
            # Performance indicators
            "throughput of call", "performance of call"
        ],
        "InfrastructureMetrics": [
            "infrastructure", "infra", "host", "cpu", "memory", "disk",
            "kubernetes", "k8s", "node", "container", "pod", "network",
            "usage", "utilization", "resource", "metric", "metrics",
            "performance", "load", "capacity", "storage"
        ],
        "Events": [
            "event", "alert", "incident", "issue", "outage", "problem",
            "notification", "warning"
        ]
    }
    
    def __init__(self, confidence_threshold: float = 0.15):
        """
        Initialize the multi-tech router.
        
        Args:
            confidence_threshold: Minimum confidence score to consider a technology
                                 (default 0.15 to account for large keyword lists)
        """
        self.confidence_threshold = confidence_threshold
    
    def detect_technologies(self, query: str) -> List[TechnologyDetection]:
        """
        Detect all relevant technologies in a query.
        
        Args:
            query: User query string
            
        Returns:
            List of TechnologyDetection objects sorted by confidence (highest first)
        """
        query_lower = query.lower()
        detections = []
        
        for tech_name, keywords in self.TECHNOLOGY_KEYWORDS.items():
            # Count keyword matches
            matches = sum(1 for keyword in keywords if keyword in query_lower)
            
            if matches > 0:
                # Improved confidence calculation
                # Use a logarithmic scale to handle large keyword lists better
                # More matches = higher confidence, but with diminishing returns
                base_confidence = matches / len(keywords)
                # Scale up: multiply by 5 for better sensitivity
                confidence = min(base_confidence * 5, 1.0)
                
                if confidence >= self.confidence_threshold:
                    detections.append(TechnologyDetection(
                        name=tech_name,
                        confidence=round(confidence, 2)
                    ))
        
        # Sort by confidence (highest first)
        detections.sort(key=lambda x: x.confidence, reverse=True)
        
        logger.info(f"Detected technologies: {[(d.name, d.confidence) for d in detections]}")
        
        return detections
    
    def is_cross_technology_query(self, query: str) -> bool:
        """
        Determine if a query requires cross-technology analysis.
        
        Args:
            query: User query string
            
        Returns:
            True if query appears to need multiple technologies
        """
        query_lower = query.lower()
        
        # Keywords that suggest cross-technology queries
        cross_tech_keywords = [
            " and ", " along with ", " also ", " compare ", " correlate ",
            " correlation ", " both ", " together ", " as well as "
        ]
        
        return any(keyword in query_lower for keyword in cross_tech_keywords)
    
    def should_fan_out(self, detections: List[TechnologyDetection], query: str) -> bool:
        """
        Decide if query should fan out to multiple technologies.
        
        Args:
            detections: List of detected technologies
            query: Original query string
            
        Returns:
            True if query should be executed across multiple technologies
        """
        # Fan out if:
        # 1. Multiple technologies detected with similar confidence
        # 2. Query explicitly asks for cross-technology data
        
        if len(detections) < 2:
            return False
        
        # Check if top two technologies have similar confidence (within 0.2)
        if len(detections) >= 2:
            confidence_diff = detections[0].confidence - detections[1].confidence
            if confidence_diff < 0.2 and self.is_cross_technology_query(query):
                return True
        
        return False
    
    def route_query(self, query: str) -> Dict[str, Any]:
        """
        Route a query to appropriate technology/technologies.
        
        Args:
            query: User query string
            
        Returns:
            Dictionary with routing decision:
            {
                "mode": "single" | "multi",
                "technologies": [TechnologyDetection],
                "primary": str (technology name),
                "fan_out": bool
            }
        """
        detections = self.detect_technologies(query)
        
        if not detections:
            return {
                "mode": "error",
                "error": "No technology detected in query",
                "technologies": [],
                "primary": None,
                "fan_out": False
            }
        
        # Single technology detected
        if len(detections) == 1:
            return {
                "mode": "single",
                "technologies": detections,
                "primary": detections[0].name,
                "fan_out": False
            }
        
        # Multiple technologies detected
        fan_out = self.should_fan_out(detections, query)
        
        return {
            "mode": "multi",
            "technologies": detections,
            "primary": detections[0].name,  # Highest confidence
            "fan_out": fan_out
        }
    
    def format_routing_result(self, routing: Dict[str, Any]) -> str:
        """
        Format routing result for logging/display.
        
        Args:
            routing: Routing decision dictionary
            
        Returns:
            Formatted string
        """
        if routing["mode"] == "error":
            return f"❌ {routing['error']}"
        
        techs = ", ".join([
            f"{d.name} ({d.confidence})" 
            for d in routing["technologies"]
        ])
        
        if routing["mode"] == "single":
            return f"✅ Single technology: {techs}"
        else:
            fan_out_status = "🔀 Fan-out enabled" if routing["fan_out"] else "➡️ Primary only"
            return f"✅ Multi-technology: {techs} | {fan_out_status}"


# Global router instance
_router_instance = None


def get_router(confidence_threshold: float = 0.15) -> MultiTechRouter:
    """
    Get or create the global router instance.
    
    Args:
        confidence_threshold: Minimum confidence threshold (default 0.15)
        
    Returns:
        MultiTechRouter instance
    """
    global _router_instance
    if _router_instance is None:
        _router_instance = MultiTechRouter(confidence_threshold)
    return _router_instance
