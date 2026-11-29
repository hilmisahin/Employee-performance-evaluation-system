-- Apply once to an already-running coursework database without deleting its data.
BEGIN;

UPDATE employee
SET first_name='Hilmi', last_name='Şahin', email='hilmi.sahin@example.edu', job_title='HR Administrator'
WHERE employee_id=3;

INSERT INTO employee (employee_id,department_id,manager_id,first_name,last_name,email,job_title,hire_date,employment_status) VALUES
(5,2,NULL,'Özlem','Çakır','ozlem.cakir@example.edu','HR Administrator','2021-09-01','active'),
(6,2,NULL,'Duygu','Yıldız','duygu.yildiz@example.edu','HR Administrator','2022-02-01','active'),
(7,2,NULL,'Ata İlkem','Taşpınar','ata.taspinar@example.edu','HR Administrator','2022-08-15','active')
ON CONFLICT (employee_id) DO UPDATE SET
  department_id=EXCLUDED.department_id,
  manager_id=EXCLUDED.manager_id,
  first_name=EXCLUDED.first_name,
  last_name=EXCLUDED.last_name,
  email=EXCLUDED.email,
  job_title=EXCLUDED.job_title,
  hire_date=EXCLUDED.hire_date,
  employment_status=EXCLUDED.employment_status;

INSERT INTO user_account (user_id,employee_id,username,password_hash,app_role,is_active) VALUES
(1,3,'hilmi','pbkdf2:sha256:600000$axh6YnBVw7LdzE0i$2d6e7b93fe3799845e556722bba15d994db4b17d728eccf138a8086a605a8691','admin',TRUE),
(2,5,'ozlem','pbkdf2:sha256:600000$8OtQlA8WGrJYqRSP$255277e96b545ce00bf7d473a2e7b39f81e1b028fe9a389882353a278cff1cb0','admin',TRUE),
(3,6,'duygu','pbkdf2:sha256:600000$ScDKNTjvtmXme8n0$7b019f1e62abf64e935192190cefc08b67b01b93dfaeb16050d09b8863375e4b','admin',TRUE),
(4,7,'ata','pbkdf2:sha256:600000$RLhs4LzgvRwVYVeU$e59b27128837be073d3b90cc9b4347219cff5125c9b1be54b28984b41aa1df57','admin',TRUE)
ON CONFLICT (user_id) DO UPDATE SET
  employee_id=EXCLUDED.employee_id,
  username=EXCLUDED.username,
  password_hash=EXCLUDED.password_hash,
  app_role=EXCLUDED.app_role,
  is_active=EXCLUDED.is_active;

SELECT setval(pg_get_serial_sequence('employee','employee_id'), (SELECT MAX(employee_id) FROM employee));
SELECT setval(pg_get_serial_sequence('user_account','user_id'), (SELECT MAX(user_id) FROM user_account));
COMMIT;
