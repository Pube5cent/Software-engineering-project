DROP DATABASE IF EXISTS revision_db;
CREATE DATABASE revision_db;
USE revision_db;

CREATE TABLE user (user_id INT AUTO_INCREMENT PRIMARY KEY, institutional_id VARCHAR(20) NOT NULL UNIQUE,
 full_name VARCHAR(100) NOT NULL, email VARCHAR(120) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL,
 role ENUM('Student','Lecturer','Coordinator','Admin') NOT NULL, is_active BOOLEAN DEFAULT TRUE,
 created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE system_config (config_id INT AUTO_INCREMENT PRIMARY KEY, updated_by_admin_id INT,
 config_key VARCHAR(60) NOT NULL UNIQUE, config_value TEXT, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (updated_by_admin_id) REFERENCES user(user_id));
CREATE TABLE audit_log (log_id INT AUTO_INCREMENT PRIMARY KEY, user_id INT, event_category VARCHAR(30),
 event_details TEXT, logged_at DATETIME DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES user(user_id));
CREATE TABLE course (course_id INT AUTO_INCREMENT PRIMARY KEY, coordinator_id INT NOT NULL,
 course_code VARCHAR(20) NOT NULL UNIQUE, course_name VARCHAR(100), academic_term VARCHAR(20),
 status ENUM('Active','Archived') DEFAULT 'Active', FOREIGN KEY (coordinator_id) REFERENCES user(user_id));
CREATE TABLE course_enrollment (enrollment_id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, course_id INT NOT NULL,
 course_role ENUM('Student','Lecturer') NOT NULL, enrolled_at DATETIME DEFAULT CURRENT_TIMESTAMP, UNIQUE (user_id, course_id),
 FOREIGN KEY (user_id) REFERENCES user(user_id), FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE examination (exam_id INT AUTO_INCREMENT PRIMARY KEY, course_id INT NOT NULL, exam_title VARCHAR(100),
 exam_date DATETIME NOT NULL, FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE revision_milestone (milestone_id INT AUTO_INCREMENT PRIMARY KEY, course_id INT NOT NULL, title VARCHAR(100),
 target_date DATE, description TEXT, FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE assessment_rule (rule_id INT AUTO_INCREMENT PRIMARY KEY, course_id INT NOT NULL, max_attempts INT,
 default_time_limit_min INT, FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE topic (topic_id INT AUTO_INCREMENT PRIMARY KEY, course_id INT NOT NULL, parent_topic_id INT,
 topic_title VARCHAR(120) NOT NULL, sequence_order INT, is_recommended_priority BOOLEAN DEFAULT FALSE,
 is_archived BOOLEAN DEFAULT FALSE, FOREIGN KEY (course_id) REFERENCES course(course_id),
 FOREIGN KEY (parent_topic_id) REFERENCES topic(topic_id));
CREATE TABLE question (question_id INT AUTO_INCREMENT PRIMARY KEY, topic_id INT NOT NULL, author_id INT NOT NULL, reviewer_id INT,
 question_type ENUM('Objective','Open-Ended') DEFAULT 'Objective', question_text TEXT NOT NULL, answer_options TEXT,
 correct_answer TEXT, explanation_rubric TEXT, difficulty ENUM('Easy','Medium','Hard') NOT NULL,
 status ENUM('Draft','Approved','Returned','Archived') DEFAULT 'Draft', review_comments TEXT,
 FOREIGN KEY (topic_id) REFERENCES topic(topic_id), FOREIGN KEY (author_id) REFERENCES user(user_id),
 FOREIGN KEY (reviewer_id) REFERENCES user(user_id));
CREATE TABLE question_report (report_id INT AUTO_INCREMENT PRIMARY KEY, question_id INT NOT NULL, student_id INT NOT NULL,
 issue_description TEXT, status ENUM('Open','Resolved') DEFAULT 'Open', reported_at DATETIME DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (question_id) REFERENCES question(question_id), FOREIGN KEY (student_id) REFERENCES user(user_id));
CREATE TABLE practice_attempt (attempt_id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, course_id INT NOT NULL,
 mode ENUM('Standard','Adaptive') DEFAULT 'Adaptive', time_limit_sec INT,
 status ENUM('In_Progress','Saved_Draft','Submitted','Auto_Submitted') DEFAULT 'In_Progress', total_score FLOAT,
 started_at DATETIME DEFAULT CURRENT_TIMESTAMP, submitted_at DATETIME,
 FOREIGN KEY (student_id) REFERENCES user(user_id), FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE attempt_response (response_id INT AUTO_INCREMENT PRIMARY KEY, attempt_id INT NOT NULL, question_id INT NOT NULL,
 student_answer TEXT, is_correct BOOLEAN, marks_awarded FLOAT, lecturer_feedback TEXT, is_draft BOOLEAN DEFAULT FALSE,
 FOREIGN KEY (attempt_id) REFERENCES practice_attempt(attempt_id), FOREIGN KEY (question_id) REFERENCES question(question_id));
CREATE TABLE revision_plan (plan_id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, course_id INT NOT NULL,
 plan_title VARCHAR(120), start_date DATE, target_completion_date DATE, completion_rate FLOAT DEFAULT 0,
 FOREIGN KEY (student_id) REFERENCES user(user_id), FOREIGN KEY (course_id) REFERENCES course(course_id));
CREATE TABLE study_session (session_id INT AUTO_INCREMENT PRIMARY KEY, plan_id INT NOT NULL, student_id INT NOT NULL,
 topic_id INT NOT NULL, scheduled_start DATETIME, estimated_duration_min INT, study_notes TEXT,
 is_spaced_review BOOLEAN DEFAULT FALSE, has_conflict_warning BOOLEAN DEFAULT FALSE,
 status ENUM('Scheduled','Completed','Missed','Rescheduled') DEFAULT 'Scheduled',
 FOREIGN KEY (plan_id) REFERENCES revision_plan(plan_id), FOREIGN KEY (student_id) REFERENCES user(user_id),
 FOREIGN KEY (topic_id) REFERENCES topic(topic_id));
CREATE TABLE topic_mastery (mastery_id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, topic_id INT NOT NULL,
 mastery_score FLOAT DEFAULT 0, priority_rank INT, current_interval_days INT DEFAULT 0, last_practiced_at DATETIME,
 UNIQUE (student_id, topic_id), FOREIGN KEY (student_id) REFERENCES user(user_id), FOREIGN KEY (topic_id) REFERENCES topic(topic_id));
CREATE TABLE spaced_reminder (reminder_id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, topic_id INT NOT NULL,
 due_date DATE, channel ENUM('In-App','Email') DEFAULT 'In-App', is_added_to_schedule BOOLEAN DEFAULT FALSE,
 status ENUM('Pending','Sent','Dismissed') DEFAULT 'Pending',
 FOREIGN KEY (student_id) REFERENCES user(user_id), FOREIGN KEY (topic_id) REFERENCES topic(topic_id));

INSERT INTO user (institutional_id, full_name, email, password_hash, role) VALUES
 ('S001','Aina Student','aina@test.my','demo-only','Student'),
 ('L001','Lim Lecturer','lim@test.my','demo-only','Lecturer'),
 ('C001','Devi Coordinator','devi@test.my','demo-only','Coordinator'),
 ('A001','Sam Admin','sam@test.my','demo-only','Admin');
INSERT INTO course (coordinator_id, course_code, course_name, academic_term) VALUES (3,'DB101','Database Systems','2026/27');
INSERT INTO course_enrollment (user_id, course_id, course_role) VALUES (1,1,'Student'),(2,1,'Lecturer');
INSERT INTO examination (course_id, exam_title, exam_date) VALUES (1,'Final', CURDATE() + INTERVAL 12 DAY);
INSERT INTO topic (course_id, topic_title, sequence_order) VALUES (1,'SQL Basics',1),(1,'Normalisation',2);
INSERT INTO question (topic_id, author_id, reviewer_id, question_text, answer_options, correct_answer, explanation_rubric, difficulty, status) VALUES
 (1,2,3,'Which command reads rows?','SELECT|INSERT|DROP','SELECT','SELECT retrieves data.','Easy','Approved'),
 (1,2,3,'Which clause filters groups?','WHERE|HAVING|ORDER BY','HAVING','HAVING filters after GROUP BY.','Medium','Approved'),
 (1,2,3,'Which join keeps all left rows?','INNER|LEFT|CROSS','LEFT','LEFT JOIN keeps unmatched left rows.','Hard','Approved'),
 (2,2,3,'1NF requires atomic values.','True|False','True','Each cell holds one value.','Easy','Approved'),
 (2,2,3,'Which form removes partial dependencies?','1NF|2NF|3NF','2NF','2NF removes partial dependencies.','Medium','Approved'),
 (2,2,3,'Which form removes transitive dependencies?','1NF|2NF|3NF','3NF','3NF removes transitive dependencies.','Hard','Approved');