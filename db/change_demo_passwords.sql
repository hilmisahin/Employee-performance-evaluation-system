-- Run once against an existing database to update the three non-admin demo accounts.
-- Passwords are Werkzeug PBKDF2-SHA256 hashes; plaintext is not stored.
BEGIN;

UPDATE user_account SET password_hash='pbkdf2:sha256:600000$r2X6BzGNjTRXjk0b$109be6f57193f017aaa8653ab906d9c0b3c1de4f5e7da10f85753512db76d20d' WHERE username='hr_demo';
UPDATE user_account SET password_hash='pbkdf2:sha256:600000$IzWpghsgLDjYyzad$1a19358cefb0e10ca642b9443d2d64ea7663e7598238843300b4e28bcbea90ea' WHERE username='reviewer_demo';
UPDATE user_account SET password_hash='pbkdf2:sha256:600000$6kZ6Q2x9yoUUSV6O$033547983a0f7b0512e737c31178a19043bbb49c59ff02a2156a6ddd994f192c' WHERE username='employee_demo';

COMMIT;
