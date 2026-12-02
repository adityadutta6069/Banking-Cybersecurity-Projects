-- The Python entry point builds snapshot from grants effective on the chosen date.
-- COALESCE keeps an orphan grant visible and gives it a review owner.
WITH checked AS (
    SELECT g.grant_id, g.employee_id, g.permission, s.status, s.team,
           COALESCE(s.manager, 'Identity operations') AS owner
    FROM snapshot AS g
    LEFT JOIN staff AS s ON s.employee_id = g.employee_id
),
conflicted AS (
    SELECT employee_id
    FROM checked
    WHERE status = 'active' AND permission IN ('create_payment', 'approve_payment')
    GROUP BY employee_id
    HAVING COUNT(DISTINCT permission) = 2
)
SELECT 'Orphan grant' AS control, employee_id, owner, permission, grant_id
FROM checked
WHERE status IS NULL

UNION ALL
SELECT 'Departed employee', employee_id, owner, permission, grant_id
FROM checked
WHERE status = 'departed'

UNION ALL
SELECT 'Outside team policy', c.employee_id, c.owner, c.permission, c.grant_id
FROM checked AS c
WHERE c.status = 'active'
  AND NOT EXISTS (
      SELECT 1 FROM policy AS p
      WHERE p.team = c.team AND p.permission = c.permission
  )

UNION ALL
SELECT 'Conflicting payment duties', c.employee_id, c.owner,
       'create_payment + approve_payment', c.grant_id
FROM checked AS c
JOIN conflicted AS x ON x.employee_id = c.employee_id
WHERE c.permission IN ('create_payment', 'approve_payment');
