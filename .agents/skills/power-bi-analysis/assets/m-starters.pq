// Power BI Power Query (M) Starter Templates

// 1. Incremental Refresh Filter Pattern (define RangeStart & RangeEnd DateTime parameters)
let
    Source = Csv.Document(File.Contents("C:\path\to\sales.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"order_id", type text},
        {"date", type datetime},
        {"region", type text},
        {"product", type text},
        {"revenue", Currency.Type},
        {"cost", Currency.Type}
    }, "en-US"),
    FilteredIncremental = Table.SelectRows(Typed, each [date] >= RangeStart and [date] < RangeEnd)
in
    FilteredIncremental
