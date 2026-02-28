#!/usr/bin/env python3
"""Add explainers, MAU chart, simplify all 4 tabs."""
path = "/data/apps/sevenly_analytics/app.py"
with open(path) as f:
    text = f.read()

# ============================================================
# TAB 1: OVERVIEW — replace verbose expander with concise one
# ============================================================
OLD_OVERVIEW_EXPANDER = '''        if show_explanations:
            with st.expander("📚 **What is the Overview?**", expanded=False):
                st.markdown("""
                **Overview** gives a single-screen snapshot of whether your product is thriving or struggling.
                
                Think of it like a doctor's checkup - you want to catch problems early before they become serious.
                
                **The key questions:**
                - Are users coming back? (Retention)
                - Are they actively engaging? (WAU, activity counts)
                - Is usage growing or declining? (Week-over-week trends)
                
                **Color coding:**
                - 🟢 Green = Healthy, keep doing what you're doing
                - 🟡 Yellow = Monitor closely, might need attention
                - 🔴 Red = Needs immediate investigation
                """)'''

NEW_OVERVIEW_EXPANDER = '''        st.caption("Single-screen health check — are users active, engaged, and coming back?")
        if show_explanations:
            with st.expander("📚 **How to read Overview**", expanded=False):
                st.markdown("""
                **This tab answers three questions in one glance:**
                
                1. **Scale** — WAU (weekly active users) and MAU (monthly). WAU/MAU % is "stickiness": what share of monthly users are active each week. >25% is good for a consumer app; >50% is exceptional.
                2. **Engagement** — Journal entries and habit completions tell you if people are using the core features, not just opening the app.
                3. **Retention signal** — W1 Return: of users who were active for the first time, what % came back the next week. This is the earliest predictor of long-term retention.
                
                **Deltas** (green/red arrows) compare the selected period to the previous period of the same length. A negative delta isn't always bad — check if it's seasonal or a one-off.
                
                **Downloads / Ad spend** are placeholders — once connected, they let you see acquisition cost alongside engagement.
                """)'''
text = text.replace(OLD_OVERVIEW_EXPANDER, NEW_OVERVIEW_EXPANDER, 1)

# Add MAU growth chart after the insights section, before the Growth tab
OLD_GROWTH_TAB_START = '''    # ==================== GROWTH TAB ====================
    with tab_growth:
        st.header("Growth Metrics")'''

NEW_GROWTH_TAB_START = '''        # MAU over time chart
        st.divider()
        st.subheader("MAU trend")
        st.caption("Monthly active users (trailing 28 days) by week — is the active user base growing?")
        mau_trend = qdf("""
            SELECT
              w.week_start_date AS week,
              COUNT(DISTINCT w2.user_id) AS mau_28d
            FROM (SELECT DISTINCT week_start_date FROM fct_weekly_usage WHERE week_start_date BETWEEN ? AND ?) w
            CROSS JOIN LATERAL (
              SELECT DISTINCT user_id FROM fct_weekly_usage
              WHERE week_start_date BETWEEN w.week_start_date - INTERVAL '27 days' AND w.week_start_date
                AND (journaled=1 OR habit_completions>0)
            ) w2
            GROUP BY 1 ORDER BY 1
        """, [start_week, end_week])
        if len(mau_trend) > 0:
            st.line_chart(mau_trend.set_index("week")["mau_28d"])
            if show_explanations:
                st.caption("Each point = distinct users active in the 28 days ending that week. Rising = growing active base; flat = acquisition balancing churn.")
        else:
            # Fallback: simpler MAU trend without LATERAL
            mau_trend2 = qdf("""
                SELECT week_start_date AS week, COUNT(DISTINCT user_id) AS wau
                FROM fct_weekly_usage
                WHERE week_start_date BETWEEN ? AND ?
                  AND (journaled=1 OR habit_completions>0)
                GROUP BY 1 ORDER BY 1
            """, [start_week, end_week])
            if len(mau_trend2) > 0:
                st.line_chart(mau_trend2.set_index("week")["wau"])
                st.caption("Showing WAU per week (MAU trend requires more data)")

    # ==================== GROWTH TAB ====================
    with tab_growth:
        st.header("Growth Metrics")'''
text = text.replace(OLD_GROWTH_TAB_START, NEW_GROWTH_TAB_START, 1)

# ============================================================
# TAB 2: RETENTION — replace verbose expander with concise one
# ============================================================
OLD_RETENTION_EXPANDER = '''        if show_explanations:
            with st.expander("📚 **Understanding Retention (The Most Important Metric)**", expanded=False):
                st.markdown("""
                **Retention is the single most important metric for a consumer app.**
                
                Why? Because it's a lagging indicator of *everything else*:
                - Good product → users come back
                - Bad onboarding → users don't return after week 1
                - Good engagement → sustained retention
                
                **How to read a cohort retention table:**
                
                | | Week 0 | Week 1 | Week 2 | Week 3 |
                |---|--------|--------|--------|--------|
                | Jan 1 cohort | 100% | 45% | 30% | 25% |
                | Jan 8 cohort | 100% | 50% | 35% | ... |
                
                - Each **row** is a cohort (users who started that week)
                - Each **column** is weeks since they started
                - **Week 0 is always 100%** (by definition, everyone was active their first week)
                - **Week 1** is the most critical — if they don't come back in week 1, they rarely ever do
                
                **Benchmarks (consumer apps):**
                - Week 1: 40%+ is good, 25% is concerning
                - Week 4: 20%+ is good, 10% is concerning
                - Week 8: If you still have 15%+, you have real retention
                
                **What impacts retention:**
                - Week 1: Onboarding, first "aha moment", notifications setup
                - Week 2-4: Habit formation, value realization, social features
                - Week 4+: Deep product value, switching costs, community
                
                **The "smile curve":** Ideally retention flattens out (stops dropping) after week 4-8. That's your "sticky" user base.
                """)'''

NEW_RETENTION_EXPANDER = '''        st.caption("The most important metric — are users coming back after their first week?")
        if show_explanations:
            with st.expander("📚 **How to read Retention**", expanded=False):
                st.markdown("""
                **Cohort table:** Each row = users who first engaged that week. Columns = % still active N weeks later.
                - Week 0 is always 100% (by definition).
                - **Week 1 is the most critical** — if users don't return in week 1, they rarely ever do.
                
                **Benchmarks (consumer apps):**
                | | Good | Concerning |
                |---|---|---|
                | Week 1 | 40%+ | <25% |
                | Week 4 | 20%+ | <10% |
                | Week 8 | 15%+ | <5% |
                
                **Retention curve:** Should flatten ("smile curve") around weeks 4-8. If it keeps dropping, users haven't found lasting value.
                
                **Rolling 4-week retention:** Of users active in week 0, what % were active at least once in weeks 1-4. Higher = stickier product.
                
                **What to do:**
                - W1 low → fix onboarding, ensure push notifications are set up, show value on day 1
                - W4+ low → deepen features (social, streaks, personalization)
                """)'''
text = text.replace(OLD_RETENTION_EXPANDER, NEW_RETENTION_EXPANDER, 1)

# ============================================================
# TAB 3: GROWTH — replace verbose expander with concise one
# ============================================================
OLD_GROWTH_EXPANDER = '''        if show_explanations:
            with st.expander("📚 **Understanding Growth Metrics**", expanded=False):
                st.markdown("""
                **Growth metrics** answer: "Is the user base expanding?"
                
                **Key concepts:**
                
                | Metric | Definition | Why it matters |
                |--------|------------|----------------|
                | **Signups** | New accounts created | Top of funnel - are people finding/trying the app? |
                | **7-Day Activation** | % of signups who take key action in first week | Signups mean nothing if users don't engage. Activation = finding value. |
                | **Cumulative Users** | Total users over time | Shows overall trajectory - exponential, linear, or flat? |
                
                **What impacts growth:**
                - Marketing/PR → More signups
                - App store ranking → More signups
                - Onboarding flow → Better activation
                - Word of mouth → Organic signups
                
                **Red flags:**
                - High signups + low activation = onboarding problem
                - Declining signups = marketing/visibility problem
                - Flat cumulative = churn matching growth (leaky bucket)
                """)'''

NEW_GROWTH_EXPANDER = '''        st.caption("Is the user base expanding — and are new users finding value?")
        if show_explanations:
            with st.expander("📚 **How to read Growth**", expanded=False):
                st.markdown("""
                **Signups** = new accounts created. This is "top of funnel" — are people finding the app?
                
                **7-Day Activation** = % of signups who journaled or completed a habit in their first week. This is the most important growth metric: signups that don't activate are wasted. Target: 40%+.
                
                **Cumulative Users** = running total of all accounts. Useful for trajectory (exponential, linear, flat).
                
                **Red flags:**
                - High signups + low activation → onboarding problem (users try it but don't find value)
                - Declining signups → marketing/visibility problem
                - Flat cumulative → churn is matching new signups ("leaky bucket")
                """)'''
text = text.replace(OLD_GROWTH_EXPANDER, NEW_GROWTH_EXPANDER, 1)

# ============================================================
# TAB 4: PRODUCT & LOOPS — simplify Engagement header
# ============================================================
OLD_ENGAGEMENT_EXPANDER = '''    with tab_engagement:
        st.header("Engagement Metrics")
        
        if show_explanations:
            with st.expander("📚 **Understanding Engagement**", expanded=False):
                st.markdown("""
                **Engagement** answers: "How deeply are users using the product?"
                
                Someone can be "active" (logged in once) but not truly "engaged" (using core features regularly).
                
                **Key concepts:**
                
                | Metric | What it tells you |
                |--------|-------------------|
                | **Activity Trends** | Are total actions going up or down over time? |
                | **Actions per User** | Depth of engagement - casual browsers vs power users |
                | **Engagement Distribution** | What % are power users vs occasional users? |
                
                **Why engagement matters more than signups:**
                - Engaged users → retain longer → tell friends → pay for premium
                - Unengaged users → churn quickly → negative reviews
                
                **What drives engagement:**
                - Habit loops (cue → routine → reward)
                - Push notifications at right times
                - Streaks and progress visualization
                - Social features (accountability)
                
                **Healthy distribution:** You want a mix, but watch for too many "Light" users (sign of weak value prop) or all "Power" users (sign you're only serving hardcore users).
                """)'''

NEW_ENGAGEMENT_EXPANDER = '''    with tab_engagement:
        st.header("Engagement & Depth")
        st.caption("How deeply are users engaging — not just opening the app, but using core features?")
        if show_explanations:
            with st.expander("📚 **How to read Engagement**", expanded=False):
                st.markdown("""
                **Activity Trends** — are total journals + habits going up or down each week?
                
                **Engagement Distribution** — what share of users are light (1-3 actions), moderate (4-10), or power users (25+)?
                - Too many "Light" users → value prop is weak, users open but don't go deep
                - Mostly "Power" users → great depth, but you may not be growing the base
                
                **Actions per Active User** — depth metric. <5 actions/week means casual; 10+ means habitual usage.
                """)'''
text = text.replace(OLD_ENGAGEMENT_EXPANDER, NEW_ENGAGEMENT_EXPANDER, 1)

# Simplify Features header
OLD_FEATURES_EXPANDER = '''    with tab_features:
        st.header("Feature Adoption")
        
        if show_explanations:
            with st.expander("📚 **Understanding Feature Adoption**", expanded=False):
                st.markdown("""
                **Feature adoption** answers: "Which features are users actually using?"
                
                **Why this matters:**
                - Features nobody uses → candidates for removal (reduce complexity)
                - Features everyone uses → core value, protect at all costs
                - Features some use heavily → opportunities for promotion
                
                **Key metrics:**
                
                | Metric | What to look for |
                |--------|------------------|
                | **Adoption %** | What % of active users use this feature? |
                | **Prompt completion** | For optional fields, are users bothering? |
                | **Popular items** | Which specific habits/goals resonate? |
                
                **Decision framework:**
                - <10% adoption → Consider removing or completely redesigning
                - 10-50% adoption → Test promoting it more visibly
                - >50% adoption → Core feature, don't mess with it
                
                **Example insight:** If "Mantra" prompt has 15% completion but "Gratitude" has 70%, maybe gratitude resonates more with users. Consider making mantra optional or removing it.
                """)'''

NEW_FEATURES_EXPANDER = '''    with tab_features:
        st.divider()
        st.header("Feature Adoption & Loops")
        st.caption("Which features do users actually use — and which drive viral growth?")
        if show_explanations:
            with st.expander("📚 **How to read Feature Adoption**", expanded=False):
                st.markdown("""
                **Adoption %** = what share of active users use this feature in the last 4 weeks.
                - <10% → candidate for removal or redesign
                - 10-50% → try promoting more visibly
                - >50% → core feature, protect it
                
                **Journal Prompts** — completion rates for optional fields (gratitude, mantra, mood). Low completion = users don't find it valuable; high = it's a keeper.
                
                **Popular Habits** — which specific habits are users tracking? High completion % = "sticky" habits users follow through on.
                """)'''
text = text.replace(OLD_FEATURES_EXPANDER, NEW_FEATURES_EXPANDER, 1)

# Simplify Segments header
OLD_SEGMENTS_EXPANDER = '''    with tab_segments:
        st.header("User Segments")
        
        if show_explanations:
            with st.expander("📚 **Understanding User Segments**", expanded=False):
                st.markdown("""
                **Segmentation** helps you understand that not all users are the same.
                
                **Why segment?**
                - Different segments need different treatment
                - Averages hide important differences
                - Helps prioritize product decisions
                
                **Common segments:**
                
                | Segment | Who they are | What to do |
                |---------|--------------|------------|
                | **New users** | < 30 days old | Focus on activation + onboarding |
                | **At risk** | No activity in 1-2 weeks | Re-engagement campaigns |
                | **Churned** | No activity 2+ weeks | Win-back or let go |
                | **Power users** | High engagement | Learn from them, don't annoy them |
                
                **Key insight:** If "New Users" have much lower engagement than "Established," your onboarding isn't teaching habits. If they're similar, new users are ramping well.
                """)'''

NEW_SEGMENTS_EXPANDER = '''    with tab_segments:
        st.divider()
        st.header("User Segments")
        st.caption("Not all users are the same — segment to find where to focus.")
        if show_explanations:
            with st.expander("📚 **How to read Segments**", expanded=False):
                st.markdown("""
                **Tenure** — how old are your users? If most are <30 days, the app is in early growth. If most are 3+ months, you have a stable base.
                
                **Active vs Churned** — "At Risk" users haven't engaged in 2-4 weeks. They're your best re-engagement targets (they already activated but are slipping). "Churned" users (2+ weeks inactive) are harder to win back.
                
                **Segment Comparison** — journals/user and habits/user for new vs established users. If new users have much lower engagement, onboarding needs work. If similar, they're ramping well.
                """)'''
text = text.replace(OLD_SEGMENTS_EXPANDER, NEW_SEGMENTS_EXPANDER, 1)

with open(path, 'w') as f:
    f.write(text)
print("Done: explainers simplified, MAU chart added")
