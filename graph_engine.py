import logging
from typing import Dict, List, Tuple, Set
from collections import defaultdict, deque

import networkx as nx
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class GraphProcessingEngine:
    """Process transaction data into financial crime detection graph"""
    
    def __init__(self, config):
        self.config = config
        self.graph = nx.DiGraph()
        self.account_features = {}
        self.edge_features = defaultdict(dict)
    
    def build_graph_from_transactions(self, 
                                     transactions_df: pd.DataFrame) -> nx.DiGraph:
        """
        Build directed graph from transaction data
        
        Args:
            transactions_df: DataFrame with transactions
        
        Returns:
            NetworkX directed graph
        """
        try:
            logger.info(f"Building graph from {len(transactions_df)} transactions")
            
            self.graph = nx.DiGraph()
            
            # Add edges (transactions)
            for _, row in transactions_df.iterrows():
                source = row['SourceAccount']
                target = row['TargetAccount']
                amount = float(row.get('Amount', 0))
                risk_score = float(row.get('RiskScore', 0))
                
                # Add edge with attributes
                if self.graph.has_edge(source, target):
                    # Aggregate transaction
                    edge_data = self.graph[source][target]
                    edge_data['count'] += 1
                    edge_data['total_amount'] += amount
                    edge_data['max_amount'] = max(edge_data['max_amount'], amount)
                    edge_data['avg_risk_score'] = (
                        (edge_data['avg_risk_score'] * (edge_data['count'] - 1) + risk_score) /
                        edge_data['count']
                    )
                else:
                    self.graph.add_edge(source, target, 
                                       count=1,
                                       total_amount=amount,
                                       max_amount=amount,
                                       avg_risk_score=risk_score)
            
            logger.info(f"Graph built: {len(self.graph.nodes())} nodes, {len(self.graph.edges())} edges")
            return self.graph
        
        except Exception as e:
            logger.error(f"Graph building failed: {str(e)}")
            raise
    
    def calculate_network_metrics(self, fast_mode=False):
        """
        Calculate graph metrics for all nodes
        
        Args:
            fast_mode: Skip expensive calculations if True
        """
        try:
            logger.info("Calculating network metrics...")
            
            # Basic metrics (always calculated)
            degree = dict(self.graph.degree())
            in_degree = dict(self.graph.in_degree())
            out_degree = dict(self.graph.out_degree())
            
            # PageRank (faster than betweenness)
            try:
                pagerank = nx.pagerank(self.graph, weight='total_amount')
            except:
                pagerank = nx.pagerank(self.graph)
            
            # Store basic metrics
            for node in self.graph.nodes():
                self.account_features[node] = {
                    'degree': degree.get(node, 0),
                    'in_degree': in_degree.get(node, 0),
                    'out_degree': out_degree.get(node, 0),
                    'pagerank': pagerank.get(node, 0),
                    'is_mule': False,
                    'is_command_center': False,
                    'crime_ring_id': None
                }
            
            # Skip expensive calculations in fast mode
            if fast_mode:
                logger.info("Fast mode: Skipping betweenness centrality and community detection")
                return
            
            # Expensive calculations - only for production/full analysis
            logger.info("Calculating betweenness centrality...")
            try:
                betweenness = nx.betweenness_centrality(self.graph, weight='total_amount')
                for node, score in betweenness.items():
                    self.account_features[node]['betweenness'] = score
            except Exception as e:
                logger.warning(f"Betweenness calculation failed: {str(e)}")
                # Set default betweenness
                for node in self.graph.nodes():
                    self.account_features[node]['betweenness'] = 0.0
            
            logger.info("Detecting communities...")
            try:
                communities = nx.community.louvain_communities(self.graph, weight='total_amount')
                for i, community in enumerate(communities):
                    for node in community:
                        self.account_features[node]['community'] = i
            except Exception as e:
                logger.warning(f"Community detection failed: {str(e)}")
                # Set default community
                for node in self.graph.nodes():
                    self.account_features[node]['community'] = 0
            
            logger.info("Network metrics calculated")
            
        except Exception as e:
            logger.error(f"Network metrics calculation failed: {str(e)}")
            raise
    
    def detect_crime_rings(self, 
                          min_ring_size: int = 3) -> List[List[str]]:
        """
        Detect potential fraud rings using graph algorithms
        
        Args:
            min_ring_size: Minimum number of accounts to form a ring
        
        Returns:
            List of detected crime rings (lists of account IDs)
        """
        try:
            logger.info("Detecting crime rings")
            
            rings = []
            
            # Find strongly connected components (cycles)
            strongly_connected = list(nx.strongly_connected_components(self.graph))
            
            for component in strongly_connected:
                if len(component) >= min_ring_size:
                    # Filter by high activity
                    subgraph_total = sum(
                        self.graph[u][v].get('total_amount', 0)
                        for u, v in self.graph.edges()
                        if u in component and v in component
                    )
                    
                    # Only include high-value components
                    if subgraph_total > 100000:  # Threshold
                        rings.append(list(component))
            
            logger.info(f"Detected {len(rings)} crime rings")
            return rings
        
        except Exception as e:
            logger.error(f"Ring detection failed: {str(e)}")
            return []
    
    def identify_mule_accounts(self, 
                              velocity_threshold: int = 50,
                              balance_threshold: float = 10000) -> List[str]:
        """
        Identify mule accounts (high velocity, low balance)
        
        Args:
            velocity_threshold: Min transactions per day
            balance_threshold: Max account balance
        
        Returns:
            List of mule account IDs
        """
        mules = []
        
        for account_id, metrics in self.account_features.items():
            in_degree = metrics.get('in_degree', 0)
            out_degree = metrics.get('out_degree', 0)
            
            # Mule accounts have high transaction velocity
            total_degree = in_degree + out_degree
            
            if total_degree >= velocity_threshold:
                # In real scenario, check balance from account data
                mules.append(account_id)
        
        logger.info(f"Identified {len(mules)} potential mule accounts")
        return mules
    
    def identify_command_centers(self) -> List[str]:
        """
        Identify command center accounts (low transaction count, high authority)
        
        Returns:
            List of command center account IDs
        """
        command_centers = []
        
        for account_id, metrics in self.account_features.items():
            # Command centers have high betweenness but low degree
            betweenness = metrics.get('betweenness', 0)
            degree = metrics.get('in_degree', 0) + metrics.get('out_degree', 0)
            
            if betweenness > 0.1 and degree < 20:
                command_centers.append(account_id)
        
        logger.info(f"Identified {len(command_centers)} potential command centers")
        return command_centers
    
    def find_path_between_accounts(self, 
                                  source: str,
                                  target: str) -> Tuple[bool, List[str]]:
        """
        Find transaction path between two accounts
        
        Args:
            source: Source account ID
            target: Target account ID
        
        Returns:
            Tuple of (path_exists, path)
        """
        try:
            if not self.graph.has_node(source) or not self.graph.has_node(target):
                return False, []
            
            path = nx.shortest_path(self.graph, source, target)
            return True, path
        except nx.NetworkXNoPath:
            return False, []
    
    def get_subgraph_stats(self, nodes: List[str]) -> Dict:
        """
        Get statistics for a subgraph of accounts
        
        Args:
            nodes: List of account IDs
        
        Returns:
            Dictionary of subgraph statistics
        """
        subgraph = self.graph.subgraph(nodes)
        
        total_transactions = len(subgraph.edges())
        total_amount = sum(
            self.graph[u][v].get('total_amount', 0)
            for u, v in subgraph.edges()
        )
        
        return {
            'node_count': len(subgraph.nodes()),
            'edge_count': total_transactions,
            'total_amount': total_amount,
            'avg_transaction_value': total_amount / total_transactions if total_transactions > 0 else 0,
        }
