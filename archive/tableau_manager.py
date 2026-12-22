import os
import logging
import shutil
from datetime import datetime
from typing import Optional, Dict, List

import pandas as pd

logger = logging.getLogger(__name__)


class TableauDesktopManager:
    """Manage Tableau Desktop integration for local development"""
    
    def __init__(self, config):
        self.config = config
        self.data_dir = config.TABLEAU_DATA_DIR
        self.workbooks_dir = config.TABLEAU_WORKBOOKS_DIR
        self.extracts_dir = config.TABLEAU_EXTRACTS_DIR
        
        # Ensure directories exist
        for directory in [self.data_dir, self.workbooks_dir, self.extracts_dir]:
            if directory and not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)
                logger.info(f"Created directory: {directory}")
    
    def copy_hyper_to_tableau_data(self, 
                                  hyper_file_path: str,
                                  datasource_name: str) -> bool:
        """
        Copy Hyper file to Tableau data directory for use in Tableau Desktop
        
        Args:
            hyper_file_path: Path to Hyper file
            datasource_name: Name for the datasource
        
        Returns:
            True if successful
        """
        try:
            if not self.data_dir:
                logger.error("Tableau data directory not configured")
                return False
            
            if not os.path.exists(hyper_file_path):
                logger.error(f"Hyper file not found: {hyper_file_path}")
                return False
            
            # Create destination path
            dest_filename = f"{datasource_name}.hyper"
            dest_path = os.path.join(self.data_dir, dest_filename)
            
            # Copy file
            shutil.copy2(hyper_file_path, dest_path)
            
            logger.info(f"Hyper file copied to Tableau data directory: {dest_path}")
            logger.info(f"   You can now connect to this data source in Tableau Desktop")
            logger.info(f"   File location: {dest_path}")
            
            return True
        
        except Exception as e:
            logger.error(f"Failed to copy Hyper file: {str(e)}")
            return False
    
    def create_tableau_packaged_workbook(self,
                                        hyper_file_path: str,
                                        workbook_name: str) -> Optional[str]:
        """
        Create a Tableau packaged workbook (.twbx) with Hyper data
        
        Args:
            hyper_file_path: Path to Hyper file
            workbook_name: Name for the workbook
        
        Returns:
            Path to created .twbx file
        """
        try:
            if not self.workbooks_dir:
                logger.error("Tableau workbooks directory not configured")
                return None
            
            # For demonstration, we'll create a simple placeholder
            # In production, you would use Tableau's tabcmd or Python API
            
            twbx_path = os.path.join(self.workbooks_dir, f"{workbook_name}.twbx")
            
            # Create a placeholder file (in production, use actual Tableau automation)
            with open(twbx_path, 'w') as f:
                f.write(f"# Placeholder for {workbook_name}\n")
                f.write(f"# Hyper data source: {hyper_file_path}\n")
                f.write(f"# Created: {datetime.now()}\n")
            
            logger.info(f"Placeholder workbook created: {twbx_path}")
            logger.info(f"   Note: In production, this would be a real .twbx file")
            
            return twbx_path
        
        except Exception as e:
            logger.error(f"Failed to create workbook: {str(e)}")
            return None
    
    def get_available_hyper_files(self) -> List[str]:
        """
        Get list of available Hyper files in Tableau data directory
        
        Returns:
            List of Hyper file names
        """
        try:
            if not self.data_dir or not os.path.exists(self.data_dir):
                return []
            
            hyper_files = []
            for file in os.listdir(self.data_dir):
                if file.endswith('.hyper'):
                    hyper_files.append(file)
            
            logger.info(f"Found {len(hyper_files)} Hyper files in Tableau data directory")
            return hyper_files
        
        except Exception as e:
            logger.error(f"Error listing Hyper files: {str(e)}")
            return []
    
    def refresh_data_source_info(self, datasource_name: str) -> Dict:
        """
        Get information about a data source
        
        Args:
            datasource_name: Name of the data source
        
        Returns:
            Dictionary with data source info
        """
        try:
            if not self.data_dir:
                return {}
            
            hyper_path = os.path.join(self.data_dir, f"{datasource_name}.hyper")
            
            if not os.path.exists(hyper_path):
                return {'error': 'Data source not found'}
            
            # Get file stats
            stats = os.stat(hyper_path)
            
            return {
                'name': datasource_name,
                'path': hyper_path,
                'size_mb': round(stats.st_size / (1024 * 1024), 2),
                'created': datetime.fromtimestamp(stats.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(stats.st_mtime).isoformat(),
                'status': 'available'
            }
        
        except Exception as e:
            logger.error(f"Error getting data source info: {str(e)}")
            return {'error': str(e)}
    
    def setup_bridge_integration(self, hyper_file_path: str) -> bool:
        """
        Setup Tableau Bridge integration for scheduled refreshes
        
        Args:
            hyper_file_path: Path to Hyper file
        
        Returns:
            True if setup successful
        """
        try:
            logger.info("Setting up Tableau Bridge integration...")
            logger.info("Note: Tableau Bridge requires separate configuration")
            logger.info(f"1. Place Hyper files in: {self.data_dir}")
            logger.info(f"2. Configure Tableau Bridge to monitor this directory")
            logger.info(f"3. Set up refresh schedules in Tableau Cloud/Server")
            
            return True
        
        except Exception as e:
            logger.error(f"Bridge setup error: {str(e)}")
            return False
