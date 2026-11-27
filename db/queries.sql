-- Query 1: evaluation details joined to employee, department, reviewer,
-- evaluation period, criterion and score.
SELECT e.first_name || ' ' || e.last_name AS employee,
       d.name AS department, p.name AS period,
       r.first_name || ' ' || r.last_name AS reviewer,
       c.name AS criterion, s.score, s.evidence
FROM evaluation_score s
JOIN evaluation ev USING (evaluation_id)
JOIN employee e ON e.employee_id = ev.employee_id
JOIN department d USING (department_id)
JOIN employee r ON r.employee_id = ev.reviewer_id
JOIN evaluation_period p USING (period_id)
JOIN criterion c USING (criterion_id)
ORDER BY employee, criterion;

-- Query 2: department performance for a selected period.
SELECT d.name AS department,
       ROUND(AVG(s.score)::numeric, 2) AS mean_score_5,
       ROUND(AVG(s.score)::numeric * 20, 1) AS normalized_percent,
       COUNT(DISTINCT ev.employee_id) AS evaluated_employees
FROM evaluation ev
JOIN employee e ON e.employee_id = ev.employee_id
JOIN department d USING (department_id)
JOIN evaluation_score s USING (evaluation_id)
JOIN evaluation_period p USING (period_id)
WHERE p.name = '2026 H1'
GROUP BY d.department_id, d.name
ORDER BY mean_score_5 DESC, d.name;

-- Query 3: employees whose mean score exceeds the organization-wide mean.
SELECT e.employee_id, e.first_name || ' ' || e.last_name AS employee,
       d.name AS department, ROUND(AVG(s.score)::numeric, 2) AS employee_mean,
       (SELECT ROUND(AVG(s2.score)::numeric, 2)
          FROM evaluation_score s2
          JOIN evaluation ev2 USING (evaluation_id)
          JOIN evaluation_period p2 USING (period_id)
         WHERE p2.name = '2026 H1') AS company_mean
FROM employee e
JOIN department d USING (department_id)
JOIN evaluation ev ON ev.employee_id = e.employee_id
JOIN evaluation_period p USING (period_id)
JOIN evaluation_score s USING (evaluation_id)
WHERE p.name = '2026 H1'
GROUP BY e.employee_id, e.first_name, e.last_name, d.name
HAVING AVG(s.score) > (
  SELECT AVG(s2.score)
  FROM evaluation_score s2
  JOIN evaluation ev2 USING (evaluation_id)
  JOIN evaluation_period p2 USING (period_id)
  WHERE p2.name = '2026 H1'
)
ORDER BY employee_mean DESC;
