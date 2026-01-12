import logging
import logging.handlers
import json
# from pythonjsonlogger import jsonlogger
from prometheus_client import Counter, Histogram, Gauge, generate_latest
from datetime import datetime

logger = logging.getLogger(__name__)


class MonitoringSetup:
    """Setup monitoring and logging"""
    
    def __init__(self, config):
        self.config = config
        self._setup_logging()
        self._setup_metrics()
    
    def _setup_logging(self):
        """Configure structured logging"""
        
        # JSON file handler
        try:
            json_handler = logging.handlers.RotatingFileHandler(
                './logs/crime_detection.log',
                maxBytes=100 * 1024 * 1024,  # 100MB
                backupCount=10
            )
            json_formatter = logging.Formatter(
                '%(asctime)s %(levelname)s %(name)s %(message)s'
            )
            json_handler.setFormatter(json_formatter)
            
            # Audit log handler
            audit_handler = logging.handlers.RotatingFileHandler(
                './logs/crime_detection_audit.log',
                maxBytes=50 * 1024 * 1024,  # 50MB
                backupCount=20
            )
            audit_handler.setFormatter(json_formatter)
            
            # Root logger
            root_logger = logging.getLogger()
            root_logger.setLevel(self.config.LOG_LEVEL)
            root_logger.addHandler(json_handler)
            
            # Audit logger
            audit_logger = logging.getLogger('audit')
            audit_logger.addHandler(audit_handler)
            
        except Exception as e:
            print(f"Warning: Could not setup file logging: {str(e)}")
            # Setup basic console logging as fallback
            logging.basicConfig(
                level=self.config.LOG_LEVEL,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
    
    def _setup_metrics(self):
        """Setup Prometheus metrics"""
        
        # Counters
        self.fraud_detections = Counter(
            'fraud_detections_total',
            'Total fraud detections',
            ['severity']
        )
        
        self.api_requests = Counter(
            'api_requests_total',
            'Total API requests',
            ['method', 'endpoint', 'status']
        )
        
        self.cases_created = Counter(
            'cases_created_total',
            'Total cases created'
        )
        
        # Histograms
        self.api_latency = Histogram(
            'api_latency_seconds',
            'API latency',
            ['endpoint']
        )
        
        self.fraud_score_distribution = Histogram(
            'fraud_score_distribution',
            'Fraud score distribution',
            buckets=(0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
        )
        
        # Gauges
        self.active_rings = Gauge(
            'active_crime_rings',
            'Number of active crime rings'
        )
        
        self.graph_nodes = Gauge(
            'graph_nodes_total',
            'Total nodes in graph'
        )
        
        self.graph_edges = Gauge(
            'graph_edges_total',
            'Total edges in graph'
        )
        
        logger.info("Prometheus metrics initialized")


def get_metrics_response():
    """Get Prometheus metrics"""
    return generate_latest().decode('utf-8')
