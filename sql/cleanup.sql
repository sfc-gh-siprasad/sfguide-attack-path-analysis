-- Attack Path Analysis: cleanup. Removes everything sql/setup.sql created.
-- ATTACK_PATH_ROLE owns the database (see setup.sql), so it drops the database first.
USE ROLE ATTACK_PATH_ROLE;
DROP DATABASE IF EXISTS ATTACK_PATH;   -- tables, views, path explanations
USE ROLE ACCOUNTADMIN;   -- the role used in Part A of setup.sql; change both if you used another
DROP WAREHOUSE IF EXISTS ATTACK_PATH_WH;
DROP ROLE IF EXISTS ATTACK_PATH_ROLE;
