-- QuickRide | MySQL 8.0.16 or later. Run this entire file in Workbench.
-- The three demo usernames are customer, driver and admin. Password: Ride1234!
-- Running this file again preserves existing records and changed passwords.
CREATE DATABASE IF NOT EXISTS quickride CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE quickride;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('Customer','Driver','Admin') NOT NULL,
    name VARCHAR(80) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL UNIQUE,
    address VARCHAR(180) NOT NULL,
    username VARCHAR(40) NOT NULL UNIQUE,
    password_hash VARCHAR(120) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

-- One current vehicle per driver. Each booking keeps its own vehicle and fare.
CREATE TABLE IF NOT EXISTS drivers (
    user_id INT PRIMARY KEY,
    vehicle_type ENUM('Standard','Comfort','XL') NOT NULL,
    vehicle VARCHAR(80) NOT NULL,
    plate VARCHAR(24) NOT NULL UNIQUE,
    licence VARCHAR(48) NOT NULL UNIQUE,
    document MEDIUMBLOB,
    approval ENUM('Pending','Approved','Rejected') NOT NULL DEFAULT 'Pending',
    review_note VARCHAR(200) NOT NULL DEFAULT '',
    location VARCHAR(120) NOT NULL DEFAULT '',
    available BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bookings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    driver_id INT,
    pickup VARCHAR(150) NOT NULL,
    destination VARCHAR(150) NOT NULL,
    pickup_time DATETIME NOT NULL,
    vehicle_type ENUM('Standard','Comfort','XL') NOT NULL,
    fare DECIMAL(9,2) NOT NULL CHECK (fare > 0),
    status ENUM('Requested','Accepted','In progress','Completed','Cancelled') NOT NULL DEFAULT 'Requested',
    car_details VARCHAR(120),
    finished_at DATETIME,
    paid BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (customer_id) REFERENCES users(id),
    FOREIGN KEY (driver_id) REFERENCES drivers(user_id),
    INDEX (status, vehicle_type, pickup_time)
) ENGINE=InnoDB;

-- Passing on a request hides it only for that driver.
CREATE TABLE IF NOT EXISTS declined_requests (
    booking_id INT NOT NULL,
    driver_id INT NOT NULL,
    PRIMARY KEY (booking_id, driver_id),
    FOREIGN KEY (booking_id) REFERENCES bookings(id),
    FOREIGN KEY (driver_id) REFERENCES drivers(user_id)
) ENGINE=InnoDB;

START TRANSACTION;
INSERT INTO users (role,name,email,phone,address,username,password_hash) VALUES
('Customer','Sophie Turner','customer@quickride.com','12025550101','Central Station','customer','8f3f2b0178643aa0b96e434d7fdece49:ba138dd6cbe19a35afcccef408c927f3a9559a16d5a910f55a61f84db6d8d4a9'),
('Driver','Marcus Lee','driver@quickride.com','12025550102','Riverside','driver','06f5b50b38944d3c3fce49062abc0a45:c8c6c72ad114f06a5f60e9e98009ba5277cd5ab2576833ed8ec62a912f79fda5'),
('Admin','Alex Morgan','admin@quickride.com','12025550103','QuickRide Office','admin','789a28944f97632ec81e1efc1bf9f085:21fb5b25acc3788f1c6cc3921114f16c12b6fedcedfbfbe7a96e2d3b50037c97')
ON DUPLICATE KEY UPDATE id=id;

INSERT INTO drivers (user_id,vehicle_type,vehicle,plate,licence,approval,review_note,location,available)
SELECT id,'Standard','Toyota Prius','QR 2048','DEMO-2048','Approved','Pre-approved demonstration account','Central Station',TRUE
FROM users WHERE username='driver' AND role='Driver' AND email='driver@quickride.com'
ON DUPLICATE KEY UPDATE user_id=user_id;
COMMIT;
