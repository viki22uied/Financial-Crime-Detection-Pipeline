-- Create database
CREATE DATABASE crime_detection_db;

-- Connect to database
\c crime_detection_db

-- Create users table
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100),
    name VARCHAR(100),
    role VARCHAR(50) DEFAULT 'analyst',
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create fraud cases table
CREATE TABLE fraud_cases (
    case_id SERIAL PRIMARY KEY,
    mock_case_id VARCHAR(255) UNIQUE,
    ring_id VARCHAR(255) NOT NULL,
    severity VARCHAR(50),
    num_accounts INTEGER,
    num_transactions INTEGER,
    total_amount DECIMAL(20, 2),
    status VARCHAR(50) DEFAULT 'Open',
    assigned_to INTEGER REFERENCES users(user_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP
);

-- Create fraud alerts table
CREATE TABLE fraud_alerts (
    alert_id SERIAL PRIMARY KEY,
    message_id VARCHAR(255) UNIQUE NOT NULL,
    risk_score DECIMAL(5, 2),
    is_fraud BOOLEAN,
    fraud_probability DECIMAL(5, 4),
    account_from VARCHAR(255),
    account_to VARCHAR(255),
    transaction_amount DECIMAL(20, 2),
    transaction_timestamp TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TIMESTAMP,
    acknowledged_by INTEGER REFERENCES users(user_id)
);

-- Create audit logs table
CREATE TABLE audit_logs (
    log_id SERIAL PRIMARY KEY,
    event_type VARCHAR(100),
    user_id INTEGER REFERENCES users(user_id),
    resource VARCHAR(255),
    action VARCHAR(255),
    result VARCHAR(50),
    details JSONB,
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX idx_fraud_cases_ring_id ON fraud_cases(ring_id);
CREATE INDEX idx_fraud_cases_status ON fraud_cases(status);
CREATE INDEX idx_fraud_cases_created ON fraud_cases(created_at);

CREATE INDEX idx_fraud_alerts_message_id ON fraud_alerts(message_id);
CREATE INDEX idx_fraud_alerts_risk_score ON fraud_alerts(risk_score);
CREATE INDEX idx_fraud_alerts_created ON fraud_alerts(created_at);

CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_event_type ON audit_logs(event_type);
CREATE INDEX idx_audit_logs_created ON audit_logs(created_at);

-- Insert sample user
INSERT INTO users (username, password_hash, email, name, role) VALUES 
('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj6ukx.LFvO6', 'admin@example.com', 'System Administrator', 'admin'),
('analyst', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj6ukx.LFvO6', 'analyst@example.com', 'Fraud Analyst', 'analyst');

-- Create role-based access control
CREATE ROLE crime_detection_app WITH LOGIN PASSWORD 'your-secure-password';
GRANT CONNECT ON DATABASE crime_detection_db TO crime_detection_app;
GRANT USAGE ON SCHEMA public TO crime_detection_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO crime_detection_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO crime_detection_app;
