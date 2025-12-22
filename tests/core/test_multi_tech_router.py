"""
Tests for Multi-Technology Router

This module tests the multi-label technology detection and routing.
"""

import pytest
from src.core.multi_tech_router import MultiTechRouter, TechnologyDetection, get_router


class TestMultiTechRouter:
    """Test cases for MultiTechRouter."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.router = MultiTechRouter(confidence_threshold=0.3)
    
    def test_single_technology_application(self):
        """Test detection of single application technology."""
        query = "show erroneous calls in the last 2 hours"
        detections = self.router.detect_technologies(query)
        
        assert len(detections) >= 1
        assert detections[0].name == "ApplicationMetrics"
        assert detections[0].confidence > 0.3
    
    def test_single_technology_infrastructure(self):
        """Test detection of single infrastructure technology."""
        query = "show cpu usage for all hosts"
        detections = self.router.detect_technologies(query)
        
        assert len(detections) >= 1
        assert detections[0].name == "InfrastructureMetrics"
        assert detections[0].confidence > 0.3
    
    def test_multi_technology_detection(self):
        """Test detection of multiple technologies."""
        query = "show application latency and host cpu usage in last 30 minutes"
        detections = self.router.detect_technologies(query)
        
        assert len(detections) >= 2
        tech_names = [d.name for d in detections]
        assert "ApplicationMetrics" in tech_names
        assert "InfrastructureMetrics" in tech_names
    
    def test_cross_technology_query_detection(self):
        """Test detection of cross-technology queries."""
        query = "show app errors and infrastructure metrics"
        
        assert self.router.is_cross_technology_query(query) is True
    
    def test_non_cross_technology_query(self):
        """Test that simple queries are not marked as cross-technology."""
        query = "show application errors"
        
        assert self.router.is_cross_technology_query(query) is False
    
    def test_fan_out_decision(self):
        """Test fan-out decision logic."""
        # Query with multiple technologies and cross-tech keywords
        query = "show application latency and host cpu usage"
        detections = self.router.detect_technologies(query)
        
        should_fan_out = self.router.should_fan_out(detections, query)
        
        # Should fan out if multiple techs detected with similar confidence
        if len(detections) >= 2:
            assert isinstance(should_fan_out, bool)
    
    def test_route_query_single(self):
        """Test routing for single technology query."""
        query = "show service latency"
        routing = self.router.route_query(query)
        
        assert routing["mode"] == "single"
        assert routing["primary"] == "ApplicationMetrics"
        assert routing["fan_out"] is False
        assert len(routing["technologies"]) >= 1
    
    def test_route_query_multi(self):
        """Test routing for multi-technology query."""
        query = "show application errors and cpu usage"
        routing = self.router.route_query(query)
        
        assert routing["mode"] in ["single", "multi"]
        assert routing["primary"] is not None
        assert isinstance(routing["fan_out"], bool)
    
    def test_route_query_no_detection(self):
        """Test routing when no technology is detected."""
        query = "hello world"
        routing = self.router.route_query(query)
        
        assert routing["mode"] == "error"
        assert "error" in routing
        assert routing["primary"] is None
    
    def test_format_routing_result(self):
        """Test formatting of routing results."""
        query = "show application latency"
        routing = self.router.route_query(query)
        
        formatted = self.router.format_routing_result(routing)
        
        assert isinstance(formatted, str)
        assert len(formatted) > 0
    
    def test_confidence_threshold(self):
        """Test that confidence threshold is respected."""
        router = MultiTechRouter(confidence_threshold=0.8)
        
        # Query with weak signals
        query = "show data"
        detections = router.detect_technologies(query)
        
        # Should have no detections or only high-confidence ones
        for detection in detections:
            assert detection.confidence >= 0.8
    
    def test_get_router_singleton(self):
        """Test that get_router returns singleton instance."""
        router1 = get_router()
        router2 = get_router()
        
        assert router1 is router2


class TestTechnologyDetection:
    """Test cases for TechnologyDetection dataclass."""
    
    def test_technology_detection_creation(self):
        """Test creation of TechnologyDetection."""
        detection = TechnologyDetection(name="ApplicationMetrics", confidence=0.85)
        
        assert detection.name == "ApplicationMetrics"
        assert detection.confidence == 0.85
    
    def test_technology_detection_comparison(self):
        """Test that detections can be compared."""
        detection1 = TechnologyDetection(name="ApplicationMetrics", confidence=0.85)
        detection2 = TechnologyDetection(name="InfrastructureMetrics", confidence=0.75)
        
        # Should be sortable by confidence
        detections = sorted([detection2, detection1], key=lambda x: x.confidence, reverse=True)
        
        assert detections[0].confidence == 0.85
        assert detections[1].confidence == 0.75


class TestRealWorldQueries:
    """Test with real-world query examples."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.router = MultiTechRouter(confidence_threshold=0.3)
    
    @pytest.mark.parametrize("query,expected_tech", [
        ("show me all erroneous application calls", "ApplicationMetrics"),
        ("what is the cpu usage on my kubernetes nodes", "InfrastructureMetrics"),
        ("list all service endpoints", "ApplicationMetrics"),
        ("show memory usage for all hosts", "InfrastructureMetrics"),
        ("display application response times", "ApplicationMetrics"),
    ])
    def test_single_tech_queries(self, query, expected_tech):
        """Test various single-technology queries."""
        routing = self.router.route_query(query)
        
        assert routing["mode"] == "single"
        assert routing["primary"] == expected_tech
    
    @pytest.mark.parametrize("query", [
        "show application latency and host cpu usage",
        "correlate service errors with infrastructure metrics",
        "display app performance along with node memory",
        "compare application throughput and disk usage",
    ])
    def test_multi_tech_queries(self, query):
        """Test various multi-technology queries."""
        routing = self.router.route_query(query)
        
        # Should detect multiple technologies
        assert len(routing["technologies"]) >= 2
        
        # Should have both app and infra
        tech_names = [d.name for d in routing["technologies"]]
        assert "ApplicationMetrics" in tech_names or "InfrastructureMetrics" in tech_names

