SELECT subscription_tier, count(*) AS organization_count
FROM public.organizations
GROUP BY subscription_tier
ORDER BY subscription_tier;