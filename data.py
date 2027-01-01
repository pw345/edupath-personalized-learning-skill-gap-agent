ROLE = "Data Analyst"
ROLES = {
 "Data Analyst": ["sql_filter", "sql_group", "sql_join", "excel", "stats", "python", "powerbi", "storytelling"],
 "Product Analyst": ["sql_filter", "sql_group", "sql_join", "stats", "product_metrics", "experimentation", "storytelling"],
 "Business Analyst": ["excel", "sql_filter", "stats", "sql_group", "powerbi", "storytelling"],
 "Data Scientist": ["python", "stats", "sql_filter", "sql_group", "sql_join", "machine_learning"],
}
# id: (name, prerequisite, resume keywords, resource)
SKILLS = {
 "sql_filter": ("SQL filtering", None, ["sql", "mysql", "postgresql", "sqlite"], "https://sqlbolt.com/"),
 "sql_group": ("SQL grouping", "sql_filter", ["sql", "mysql", "postgresql", "sqlite"], "https://sqlbolt.com/"),
 "sql_join": ("SQL joins", "sql_group", ["sql", "mysql", "postgresql", "sqlite"], "https://sqlbolt.com/"),
 "python": ("Python basics", None, ["python"], "https://docs.python.org/3/tutorial/"),
 "excel": ("Excel", None, ["excel"], "https://support.microsoft.com/excel"),
 "stats": ("Statistics", None, ["statistics"], "https://www.khanacademy.org/math/statistics-probability"),
 "powerbi": ("Power BI", "sql_join", ["power bi", "powerbi"], "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"),
 "product_metrics": ("Product metrics", "sql_group", ["product analytics", "product metrics", "funnel", "retention"], "https://amplitude.com/blog/product-analytics"),
 "experimentation": ("Experiment design", "stats", ["a/b testing", "ab testing", "experimentation"], "https://www.evanmiller.org/ab-testing/"),
 "storytelling": ("Data storytelling", None, ["data storytelling", "storytelling", "stakeholder"], "https://www.tableau.com/learn/articles/data-storytelling"),
 "machine_learning": ("Machine learning basics", "python", ["machine learning", "scikit-learn", "sklearn"], "https://scikit-learn.org/stable/getting_started.html"),
}
PROJECTS = {
 "sql_filter": "Explore a public dataset and write five questions answered with SQL filters.",
 "sql_group": "Build a city-level summary report using SQL aggregations.",
 "sql_join": "Combine customer and order tables to explain purchasing behavior.",
 "python": "Use Python to clean a small CSV and document the before-and-after data quality.",
 "excel": "Create a spreadsheet tracker with formulas, filters, and a summary PivotTable.",
 "stats": "Analyze a sample dataset and explain its median, spread, and one limitation.",
 "powerbi": "Build a one-page dashboard with three metrics and a clear audience-focused takeaway.",
 "product_metrics": "Define an activation funnel and retention metric for a product feature using sample event data.",
 "experimentation": "Write an A/B test plan with a hypothesis, primary metric, guardrail, and decision rule.",
 "storytelling": "Turn one chart into a short recommendation for a non-technical stakeholder.",
 "machine_learning": "Train and evaluate a simple classification model, then explain one model limitation.",
}
STRETCH_PROJECTS = {
 "sql_filter": "Build a parameterized SQL analysis with null handling and a short explanation of edge cases.",
 "sql_group": "Compare segment trends over time and validate the aggregates against a second query.",
 "sql_join": "Analyze customer-order behavior across multiple tables and document duplicate or unmatched records.",
 "python": "Create a reusable data-quality pipeline with validation checks and a concise run summary.",
 "excel": "Build a multi-sheet KPI model from raw data and explain the assumptions behind each metric.",
 "stats": "Compare two groups, quantify uncertainty, and explain what the data cannot establish.",
 "powerbi": "Design a modeled dashboard with drill-through analysis and a written decision recommendation.",
 "product_metrics": "Analyze cohort retention and funnel drop-off, then recommend one measurable product change.",
 "experimentation": "Design an A/B test with sample-size reasoning, guardrails, and a simulated result interpretation.",
 "storytelling": "Write an executive decision brief that includes the recommendation, evidence, and counter-evidence.",
 "machine_learning": "Compare a baseline with a second model, check for leakage, and explain evaluation trade-offs.",
}
SETUP = """
CREATE TABLE students(id INTEGER, name TEXT, city TEXT, score INTEGER);
INSERT INTO students VALUES (1,'Asha','Pune',82),(2,'Ravi','Nashik',67),(3,'Meena','Pune',91),(4,'John','Mumbai',55);
CREATE TABLE courses(student_id INTEGER, course TEXT);
INSERT INTO courses VALUES (1,'SQL'),(2,'Excel'),(3,'Python');
"""
CHALLENGES = {
 "sql_filter": ("Show the names of Pune students who scored above 85.",
   "SELECT name FROM students WHERE city='Pune' AND score>85"),
 "sql_group": ("Show each city and its number of students, only for cities with more than 1 student.",
   "SELECT city, COUNT(*) FROM students GROUP BY city HAVING COUNT(*)>1"),
 "sql_join": ("Show every student's name and course. Include students with no course.",
   "SELECT s.name, c.course FROM students s LEFT JOIN courses c ON s.id=c.student_id"),
}
