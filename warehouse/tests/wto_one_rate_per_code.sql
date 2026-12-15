-- A 6-digit code takes one extra rate within a notice, and no code is on the rated lists of two notices of the same
-- member: the mart takes the rate of each code once, and the app adds up the points of a member's rated notices,
-- which would count a code twice otherwise. Any row is a failure.
with rates as (
    select symbol, member, hs6, count(distinct extra_rate) as rates
    from {{ ref('stg_wto_notice_lines') }}
    group by symbol, member, hs6
),

rated as (
    select member, hs6, count(distinct symbol) as notices
    from {{ ref('stg_wto_notice_lines') }}
    where extra_rate is not null
    group by member, hs6
)

select 'two rates in one notice' as problem, member, hs6 from rates where rates > 1
union all
select 'on two rated notices' as problem, member, hs6 from rated where notices > 1
