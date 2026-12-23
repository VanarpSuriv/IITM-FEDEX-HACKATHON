SELECT
  region,
  SUM(net_revenue) / SUM(discount_count) AS avg_discount_revenue
FROM billing_joined
GROUP BY region;
