# Learning Notes

I am learning data engineering by building small projects on my own,
with AI help for code structure and explanations. These notes are what
I actually took away from this one, in my own words, so I can explain
the project without reading the code.

## What I wanted to learn

Most of my practice so far was GCP. I wanted one Azure project so the
services stop being just names: Data Factory for pipelines, ADLS Gen2
for storage, Synapse/Fabric for the warehouse SQL, and Power BI for
the report. Sales plus inventory felt like a good fit because the
business questions are easy to understand: what sold, where, and what
is about to run out.

## Ideas I can now explain

- **Medallion layers.** Bronze is the raw files exactly as they
  arrived. Silver is cleaned and typed. Gold is aggregated and ready
  for a dashboard. When a number looks wrong, I check layer by layer
  instead of guessing.
- **Data Factory pieces.** A linked service is the connection, a
  dataset is the shape and location of the data, and a pipeline is
  the steps. Activities can depend on each other, so gold only builds
  after silver succeeds.
- **Snapshot facts.** Inventory is not an event like a sale. It is a
  picture at a point in time, so the grain includes the snapshot date
  and the gold mart takes the latest picture per store and product.
- **Days of cover.** On-hand divided by average daily sales tells me
  how long stock lasts. Comparing that with supplier lead time is a
  better stock-out warning than the reorder point alone.
- **Rejects with reasons.** Bad rows are logged, not silently
  dropped. In the sample data that caught a duplicate sale, a
  negative quantity, a missing product, and negative stock.

## Problems I hit

- My first stock-out rule only used the reorder point. A product with
  stock above the reorder point but selling fast still ran out before
  the supplier could deliver, so I added the days-of-cover check.
- Discounts confused my margin math at first. Discount reduces
  revenue but not product cost, so margin percentage falls on
  promotion days. Writing the KPI in Python and checking it by hand
  on small numbers fixed my understanding.
- I kept mixing up which ADF piece was which. Writing the pipeline
  JSON by hand, slowly, helped more than clicking through the portal.

## What I would do next

- Deploy this in a real Azure subscription and fix whatever the
  portal complains about.
- Add a date dimension and incremental loading instead of full gold
  rebuilds.
- Build the Power BI report properly with DAX measures matching the
  KPI formulas here.
- Add alerts when the stock-out risk count jumps or a pipeline fails.
