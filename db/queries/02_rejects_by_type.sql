-- Rows per error type: how many messages were rejected and why.
SELECT error_type,
    count(*) AS num_rows,
    min(received_at) AS first_seen,
    max(received_at) AS last_seen
FROM rejected_messages
GROUP BY error_type
ORDER BY num_rows DESC, error_type;
