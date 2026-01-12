import logging
from datetime import datetime
from functools import wraps

from flask import Flask, request, jsonify, current_app
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

logger = logging.getLogger(__name__)


def create_api_app(config, 
                  security_manager,
                  auth_service,
                  fraud_detector,
                  graph_engine,
                  tableau_manager,
                  salesforce_manager,
                  slack_manager,
                  pipeline_orchestrator):
    """Create and configure Flask API application"""
    
    app = Flask(__name__)
    app.config.from_object(config)
    
    # Force HTTP for local development
    app.config['PREFERRED_URL_SCHEME'] = 'http'
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['FORCE_HTTPS'] = False
    
    # Security headers
    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        return response
    
    # CORS
    CORS(app, resources={r"/api/*": {
        "origins": ["http://localhost:3000", "http://localhost:5000"],
        "methods": ["GET", "POST", "PUT"],
        "allow_headers": ["Content-Type", "Authorization", "X-API-Key"]
    }})
    
    # Rate limiting
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=[f"{config.RATE_LIMIT_PER_MINUTE}/minute",
                       f"{config.RATE_LIMIT_PER_HOUR}/hour"],
        storage_uri=config.RATELIMIT_STORAGE_URL
    )
    
    # ============ AUTHENTICATION ENDPOINTS ============
    
    @app.route('/api/v1/auth/login', methods=['POST'])
    @limiter.limit("5/minute")
    def login():
        """User login endpoint"""
        try:
            data = request.get_json()
            
            if not data or not data.get('username') or not data.get('password'):
                return jsonify({'error': 'Missing username or password'}), 400
            
            success, token = auth_service.authenticate_user(
                data['username'],
                data['password']
            )
            
            if not success:
                logger.warning(f"Failed login attempt for user: {data['username']}")
                return jsonify({'error': 'Invalid credentials'}), 401
            
            return jsonify({
                'token': token,
                'token_type': 'Bearer',
                'expires_in': config.JWT_EXPIRATION_HOURS * 3600
            }), 200
        
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return jsonify({'error': 'Internal server error'}), 500
    
    # ============ FRAUD DETECTION ENDPOINTS ============
    
    @app.route('/api/v1/fraud/detect', methods=['POST'])
    @security_manager.require_jwt_token
    @limiter.limit("100/hour")
    def detect_fraud():
        """Score transaction for fraud"""
        try:
            data = request.get_json()
            
            if not data or 'transaction' not in data:
                return jsonify({'error': 'Missing transaction data'}), 400
            
            # Log audit event
            security_manager.log_audit_event(
                'fraud_detection',
                request.user_id,
                data.get('transaction', {}).get('MessageId', 'unknown'),
                'fraud_score_request',
                'started'
            )
            
            # Score transaction
            features = fraud_detector.engineer_features(
                data['transaction'],
                graph_engine.account_features,
                {}
            )
            
            risk_score, is_fraud = fraud_detector.predict_fraud_score(features)
            
            return jsonify({
                'message_id': data['transaction'].get('MessageId'),
                'risk_score': round(risk_score * 100, 2),
                'is_fraud': bool(is_fraud),
                'risk_category': _get_risk_category(risk_score * 100),
                'timestamp': datetime.utcnow().isoformat()
            }), 200
        
        except Exception as e:
            logger.error(f"Fraud detection error: {str(e)}")
            return jsonify({'error': 'Fraud detection failed'}), 500
    
    @app.route('/api/v1/fraud/detect-batch', methods=['POST'])
    @security_manager.require_jwt_token
    @security_manager.require_role(['analyst', 'manager', 'admin'])
    @limiter.limit("10/hour")
    def detect_fraud_batch():
        """Score multiple transactions"""
        try:
            data = request.get_json()
            
            if not data or 'transactions' not in data:
                return jsonify({'error': 'Missing transactions'}), 400
            
            import pandas as pd
            df = pd.DataFrame(data['transactions'])
            
            # Score transactions
            results = fraud_detector.batch_score_transactions(
                df,
                graph_engine.account_features,
                {}
            )
            
            return jsonify({
                'transaction_count': len(results),
                'fraud_count': len(results[results['IsFraud']]) if 'IsFraud' in results.columns else 0,
                'results': results.to_dict(orient='records')
            }), 200
        
        except Exception as e:
            logger.error(f"Batch detection error: {str(e)}")
            return jsonify({'error': 'Batch detection failed'}), 500
    
    # ============ CRIME RING DETECTION ENDPOINTS ============
    
    @app.route('/api/v1/rings/detect', methods=['POST'])
    @security_manager.require_jwt_token
    @security_manager.require_role(['analyst', 'manager', 'admin'])
    @limiter.limit("5/hour")
    def detect_crime_rings():
        """Detect fraud rings in transaction graph"""
        try:
            data = request.get_json()
            
            if not data or 'transactions' not in data:
                return jsonify({'error': 'Missing transaction data'}), 400
            
            # Build graph
            import pandas as pd
            df = pd.DataFrame(data['transactions'])
            graph_engine.build_graph_from_transactions(df)
            graph_engine.calculate_network_metrics()
            
            # Detect rings
            rings = graph_engine.detect_crime_rings(min_ring_size=3)
            
            # Analyze rings
            ring_analysis = []
            for ring in rings:
                stats = graph_engine.get_subgraph_stats(ring)
                ring_analysis.append({
                    'accounts': ring,
                    'account_count': len(ring),
                    **stats
                })
            
            return jsonify({
                'ring_count': len(rings),
                'rings': ring_analysis,
                'timestamp': datetime.utcnow().isoformat()
            }), 200
        
        except Exception as e:
            logger.error(f"Ring detection error: {str(e)}")
            return jsonify({'error': 'Ring detection failed'}), 500
    
    # ============ CASE MANAGEMENT ENDPOINTS ============
    
    @app.route('/api/v1/cases/create', methods=['POST'])
    @security_manager.require_jwt_token
    @security_manager.require_role(['analyst', 'manager', 'admin'])
    @limiter.limit("20/hour")
    def create_case():
        """Create Salesforce case from fraud alert"""
        try:
            data = request.get_json()
            
            if not data or 'fraud_alert' not in data:
                return jsonify({'error': 'Missing fraud alert'}), 400
            
            # Create case in Salesforce (mock)
            case_id = salesforce_manager.create_fraud_case(data['fraud_alert'])
            
            if not case_id:
                return jsonify({'error': 'Failed to create case'}), 500
            
            # Send Slack alert
            slack_manager.send_critical_fraud_alert(data['fraud_alert'])
            
            return jsonify({
                'case_id': case_id,
                'status': 'created',
                'timestamp': datetime.utcnow().isoformat()
            }), 201
        
        except Exception as e:
            logger.error(f"Case creation error: {str(e)}")
            return jsonify({'error': 'Case creation failed'}), 500
    
    # ============ DATA PROCESSING ENDPOINTS ============
    
    @app.route('/api/v1/data/process', methods=['POST'])
    @security_manager.require_jwt_token
    @security_manager.require_role(['analyst', 'manager', 'admin'])
    @limiter.limit("5/hour")
    def process_data():
        """Process real data and create Tableau extracts"""
        try:
            # Load real data using pipeline orchestrator
            transactions_df = pipeline_orchestrator._load_transactions_from_source()
            accounts_df = pipeline_orchestrator._load_accounts_from_source()
            
            if transactions_df.empty:
                return jsonify({'error': 'No transaction data available'}), 404
            
            # Build graph
            graph_engine.build_graph_from_transactions(transactions_df)
            graph_engine.calculate_network_metrics()
            
            # Score transactions
            scored_df = fraud_detector.batch_score_transactions(
                transactions_df,
                graph_engine.account_features,
                {}
            )
            
            # Create Hyper extracts
            transactions_hyper = fraud_detector.hyper_manager.create_transactions_hyper(scored_df)
            accounts_hyper = fraud_detector.hyper_manager.create_accounts_hyper(accounts_df)
            
            # Copy to Tableau Desktop directory
            tableau_manager.copy_hyper_to_tableau_data(
                transactions_hyper,
                'crime_rings_edges'
            )
            tableau_manager.copy_hyper_to_tableau_data(
                accounts_hyper,
                'crime_rings_nodes'
            )
            
            # Get statistics
            fraud_count = len(scored_df[scored_df.get('IsFraud', False)]) if 'IsFraud' in scored_df.columns else 0
            high_risk_count = len(scored_df[scored_df.get('RiskScore', 0) > 80]) if 'RiskScore' in scored_df.columns else 0
            
            return jsonify({
                'status': 'success',
                'source': 'real_datasets',
                'transactions_processed': len(scored_df),
                'accounts_processed': len(accounts_df),
                'fraud_transactions': fraud_count,
                'high_risk_transactions': high_risk_count,
                'hyper_files_created': 2,
                'tableau_data_updated': True,
                'timestamp': datetime.utcnow().isoformat()
            }), 200
        
        except Exception as e:
            logger.error(f"Data processing error: {str(e)}")
            return jsonify({'error': 'Data processing failed'}), 500
    
    # ============ HEALTH CHECK ENDPOINTS ============
    
    @app.route('/api/v1/health', methods=['GET'])
    @limiter.limit("60/minute")
    def health_check():
        """Health check endpoint"""
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'version': '2.0'
        }), 200
    
    @app.route('/api/v1/health/deep', methods=['GET'])
    @security_manager.require_api_key
    @limiter.limit("10/minute")
    def deep_health_check():
        """Deep health check with service status"""
        health_status = {
            'status': 'unknown',
            'timestamp': datetime.utcnow().isoformat(),
            'services': {
                'tableau': False,
                'salesforce': False,
                'slack': False,
                'graph_engine': False
            }
        }
        
        try:
            # Check Tableau
            health_status['services']['tableau'] = tableau_manager.get_available_hyper_files() is not None
        except:
            pass
        
        # Check Salesforce (mock)
        health_status['services']['salesforce'] = salesforce_manager is not None
        
        # Check Slack
        health_status['services']['slack'] = slack_manager.client is not None or slack_manager.webhook_url is not None
        
        health_status['services']['graph_engine'] = len(graph_engine.graph.nodes()) >= 0
        
        all_healthy = all(health_status['services'].values())
        health_status['status'] = 'healthy' if all_healthy else 'degraded'
        
        return jsonify(health_status), 200 if all_healthy else 503
    
    # ============ ERROR HANDLERS ============
    
    @app.errorhandler(400)
    def bad_request(error):
        logger.warning(f"Bad request: {str(error)}")
        return jsonify({'error': 'Bad request'}), 400
    
    @app.errorhandler(401)
    def unauthorized(error):
        logger.warning(f"Unauthorized access attempt")
        return jsonify({'error': 'Unauthorized'}), 401
    
    @app.errorhandler(403)
    def forbidden(error):
        logger.warning(f"Forbidden access: {str(error)}")
        return jsonify({'error': 'Forbidden'}), 403
    
    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        logger.warning(f"Rate limit exceeded: {request.remote_addr}")
        return jsonify({'error': 'Rate limit exceeded'}), 429
    
    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {str(error)}")
        return jsonify({'error': 'Internal server error'}), 500
    
    return app


def _get_risk_category(risk_score: float) -> str:
    """Categorize risk score"""
    if risk_score >= 95:
        return 'CRITICAL'
    elif risk_score >= 80:
        return 'HIGH'
    elif risk_score >= 60:
        return 'MEDIUM'
    elif risk_score >= 30:
        return 'LOW'
    else:
        return 'MINIMAL'
