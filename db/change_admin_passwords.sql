-- Run once against an existing database to update the four admin demo passwords.
-- Passwords are Werkzeug PBKDF2-SHA256 hashes; plaintext is not stored.
BEGIN;

UPDATE user_account SET password_hash='pbkdf2:sha256:600000$axh6YnBVw7LdzE0i$2d6e7b93fe3799845e556722bba15d994db4b17d728eccf138a8086a605a8691' WHERE username='hilmi';
UPDATE user_account SET password_hash='pbkdf2:sha256:600000$8OtQlA8WGrJYqRSP$255277e96b545ce00bf7d473a2e7b39f81e1b028fe9a389882353a278cff1cb0' WHERE username='ozlem';
UPDATE user_account SET password_hash='pbkdf2:sha256:600000$ScDKNTjvtmXme8n0$7b019f1e62abf64e935192190cefc08b67b01b93dfaeb16050d09b8863375e4b' WHERE username='duygu';
UPDATE user_account SET password_hash='pbkdf2:sha256:600000$RLhs4LzgvRwVYVeU$e59b27128837be073d3b90cc9b4347219cff5125c9b1be54b28984b41aa1df57' WHERE username='ata';

COMMIT;
