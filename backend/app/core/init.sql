-- 农牧AI系统 MySQL 初始化脚本
-- 由 docker-compose 自动执行

CREATE TABLE IF NOT EXISTS farms (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    farm_id     VARCHAR(64) UNIQUE NOT NULL,
    name        VARCHAR(128),
    livestock   VARCHAR(16) DEFAULT 'pig',
    location    VARCHAR(256),
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS barns (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    barn_id     VARCHAR(64) UNIQUE NOT NULL,
    farm_id     VARCHAR(64) NOT NULL,
    capacity    INT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (farm_id) REFERENCES farms(farm_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS environment_readings (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    date            DATE NOT NULL,
    farm_id         VARCHAR(64) NOT NULL,
    barn_id         VARCHAR(64) NOT NULL,
    livestock       VARCHAR(16) DEFAULT 'pig',
    temp_out_c      DOUBLE,
    rh_out_pct      DOUBLE,
    wind_out_m_s    DOUBLE,
    rain_mm         DOUBLE,
    temp_in_c       DOUBLE,
    rh_in_pct       DOUBLE,
    ammonia_ppm     DOUBLE,
    heat_index_proxy DOUBLE,
    co2_ppm         DOUBLE,
    light_hours     DOUBLE,
    source_type     VARCHAR(16) DEFAULT 'csv',
    ingested_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_env (date, farm_id, barn_id, source_type),
    INDEX idx_env_date (date),
    INDEX idx_env_farm (farm_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS feeding_records (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    date                DATE NOT NULL,
    farm_id             VARCHAR(64) NOT NULL,
    barn_id             VARCHAR(64) NOT NULL,
    livestock           VARCHAR(16) DEFAULT 'pig',
    feed_kg             DOUBLE,
    water_l             DOUBLE,
    mortality_count     DOUBLE,
    egg_production      INT,
    avg_egg_weight_g    DOUBLE,
    feed_conversion_g_per_egg DOUBLE,
    source_type         VARCHAR(16) DEFAULT 'csv',
    ingested_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_feed (date, farm_id, barn_id, source_type),
    INDEX idx_feed_date (date),
    INDEX idx_feed_farm (farm_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS alerts (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    date            DATE NOT NULL,
    farm_id         VARCHAR(64) NOT NULL,
    barn_id         VARCHAR(64) NOT NULL,
    alert_type      VARCHAR(64) NOT NULL,
    severity        VARCHAR(16) DEFAULT 'MEDIUM',
    value           DOUBLE,
    threshold       DOUBLE,
    suggestion      TEXT,
    workflow_run_id VARCHAR(64),
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_alert_date (date),
    INDEX idx_alert_type (alert_type),
    INDEX idx_alert_farm (farm_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tasks (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) UNIQUE NOT NULL,
    workflow_run_id VARCHAR(64) NOT NULL,
    date            DATE NOT NULL,
    farm_id         VARCHAR(64),
    barn_id         VARCHAR(64),
    alert_type      VARCHAR(64),
    severity        VARCHAR(16) DEFAULT 'MEDIUM',
    title           VARCHAR(256),
    assignee        VARCHAR(128),
    suggestion      TEXT,
    status          VARCHAR(16) DEFAULT 'OPEN',
    result          TEXT,
    action_taken    TEXT,
    operator        VARCHAR(128),
    attachment_url  VARCHAR(512) DEFAULT '',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    closed_at       DATETIME,
    in_progress_at  DATETIME,
    INDEX idx_task_status (status),
    INDEX idx_task_run (workflow_run_id),
    INDEX idx_task_date (date),
    INDEX idx_task_farm (farm_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS task_state_log (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    task_id     VARCHAR(64) NOT NULL,
    from_status VARCHAR(16),
    to_status   VARCHAR(16) NOT NULL,
    operator    VARCHAR(128) DEFAULT '',
    note        TEXT,
    timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(task_id) ON DELETE CASCADE,
    INDEX idx_log_task (task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS workflow_runs (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    run_id          VARCHAR(64) UNIQUE NOT NULL,
    workflow_id     VARCHAR(64) NOT NULL,
    total_tasks     INT DEFAULT 0,
    closed          INT DEFAULT 0,
    close_rate      DOUBLE DEFAULT 0,
    state_transitions INT DEFAULT 0,
    status          VARCHAR(16) DEFAULT 'completed',
    started_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    finished_at     DATETIME,
    INDEX idx_wf_run_workflow (workflow_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
