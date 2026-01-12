import logging
import pickle
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb

logger = logging.getLogger(__name__)


class FraudDetectionModel:
    """Machine learning model for fraud detection"""
    
    def __init__(self, config):
        self.config = config
        self.xgb_model = None
        self.rf_model = None
        self.scaler = None
        self.feature_names = None
        self._load_models()
    
    def _load_models(self):
        """Load pre-trained models from disk"""
        try:
            if os.path.exists(self.config.MODEL_XGBOOST_PATH):
                with open(self.config.MODEL_XGBOOST_PATH, 'rb') as f:
                    self.xgb_model = pickle.load(f)
                logger.info("XGBoost model loaded")
            
            if os.path.exists(self.config.MODEL_SCALER_PATH):
                with open(self.config.MODEL_SCALER_PATH, 'rb') as f:
                    self.scaler = pickle.load(f)
                logger.info("Feature scaler loaded")
            
            # If no models exist, create simple ones
            if not self.xgb_model:
                self._create_simple_models()
        
        except Exception as e:
            logger.error(f"Error loading models: {str(e)}")
            self._create_simple_models()
    
    def _create_simple_models(self):
        """Create simple rule-based models for demonstration"""
        logger.info("Creating simple rule-based fraud detection model")
        
        # Simple XGBoost model for demonstration
        self.xgb_model = xgb.XGBClassifier(
            n_estimators=10,
            max_depth=3,
            learning_rate=0.1,
            random_state=42
        )
        
        # Simple scaler
        self.scaler = StandardScaler()
        
        # Train on dummy data
        dummy_features = np.random.rand(100, 5)
        dummy_labels = np.random.randint(0, 2, 100)
        self.xgb_model.fit(dummy_features, dummy_labels)
        self.scaler.fit(dummy_features)
        
        self.feature_names = ['amount', 'velocity', 'risk_score', 'network_centrality', 'time_pattern']
    
    def engineer_features(self, 
                         transaction: Dict,
                         account_features: Dict,
                         historical_data: Dict) -> np.ndarray:
        """
        Engineer features for fraud detection
        
        Args:
            transaction: Transaction data
            account_features: Account network features
            historical_data: Historical transaction patterns
        
        Returns:
            Feature array
        """
        try:
            features = []
            
            # Amount features
            amount = float(transaction.get('Amount', 0))
            features.append(np.log1p(amount))  # Log transform
            
            # Velocity features
            source_account = transaction.get('SourceAccount', '')
            source_metrics = account_features.get(source_account, {})
            
            # Transaction velocity (in + out degree)
            in_degree = source_metrics.get('in_degree', 0)
            out_degree = source_metrics.get('out_degree', 0)
            velocity = in_degree + out_degree
            features.append(velocity)
            
            # Risk score
            risk_score = float(transaction.get('RiskScore', 0))
            features.append(risk_score / 100)  # Normalize to 0-1
            
            # Network centrality
            betweenness = source_metrics.get('betweenness_centrality', 0)
            features.append(betweenness)
            
            # Time pattern (hour of day)
            timestamp = pd.to_datetime(transaction.get('Timestamp'))
            hour = timestamp.hour if timestamp else 12
            features.append(np.sin(2 * np.pi * hour / 24))  # Cyclical encoding
            
            return np.array(features)
        
        except Exception as e:
            logger.error(f"Feature engineering failed: {str(e)}")
            return np.zeros(5)  # Return zeros if error
    
    def predict_fraud_score(self, features: np.ndarray) -> Tuple[float, bool]:
        """
        Predict fraud probability and classification
        
        Args:
            features: Feature array
        
        Returns:
            Tuple of (fraud_probability, is_fraud)
        """
        try:
            if self.xgb_model is None:
                # Simple rule-based scoring
                amount_score = min(features[0] / 10, 1.0)  # Amount score
                velocity_score = min(features[1] / 100, 1.0)  # Velocity score
                risk_score = features[2]  # Risk score
                
                fraud_probability = (amount_score + velocity_score + risk_score) / 3
                is_fraud = fraud_probability > 0.7
                
                return fraud_probability, is_fraud
            
            # Scale features
            features_scaled = self.scaler.transform(features.reshape(1, -1))
            
            # Predict probability
            fraud_probability = self.xgb_model.predict_proba(features_scaled)[0, 1]
            is_fraud = fraud_probability > 0.5
            
            return fraud_probability, is_fraud
        
        except Exception as e:
            logger.error(f"Prediction failed: {str(e)}")
            return 0.0, False
    
    def batch_score_transactions(self,
                                transactions_df: pd.DataFrame,
                                account_features: Dict,
                                historical_data: Dict) -> pd.DataFrame:
        """
        Score multiple transactions
        
        Args:
            transactions_df: DataFrame of transactions
            account_features: Account network features
            historical_data: Historical patterns
        
        Returns:
            DataFrame with fraud scores
        """
        try:
            results = []
            
            for _, transaction in transactions_df.iterrows():
                # Engineer features
                features = self.engineer_features(
                    transaction.to_dict(),
                    account_features,
                    historical_data
                )
                
                # Predict
                fraud_prob, is_fraud = self.predict_fraud_score(features)
                
                # Categorize risk
                risk_score = fraud_prob * 100
                if risk_score >= 95:
                    risk_category = 'CRITICAL'
                elif risk_score >= 80:
                    risk_category = 'HIGH'
                elif risk_score >= 60:
                    risk_category = 'MEDIUM'
                elif risk_score >= 30:
                    risk_category = 'LOW'
                else:
                    risk_category = 'MINIMAL'
                
                result = transaction.to_dict()
                result.update({
                    'FraudProbability': fraud_prob,
                    'RiskScore': risk_score,
                    'IsFraud': is_fraud,
                    'RiskCategory': risk_category
                })
                
                results.append(result)
            
            return pd.DataFrame(results)
        
        except Exception as e:
            logger.error(f"Batch scoring failed: {str(e)}")
            return pd.DataFrame()


import os
