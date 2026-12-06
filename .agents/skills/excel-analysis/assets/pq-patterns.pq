// Reusable Power Query (M) starter snippets — replace file paths and column names.

// 1. Explicit UTF-8 CSV load with en-US locale types (prevents silent date/currency swaps)
let
    Source = Csv.Document(File.Contents("C:\path\to\sales.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(
        Promoted,
        {{"order_id", type text}, {"date", type date}, {"region", type text}, {"product", type text}, {"revenue", Currency.Type}, {"cost", Currency.Type}},
        "en-US"
    )
in
    Typed

// 2. Unpivot wide monthly cross-tab columns while keeping identifier keys
// Table.UnpivotOtherColumns(PreviousStep, {"Region", "Product"}, "Month", "Amount")

// 3. Contiguous Date dimension generator in M
let
    StartDate = #date(2025, 1, 1),
    EndDate   = #date(2026, 12, 31),
    DayCount  = Duration.Days(EndDate - StartDate) + 1,
    DateList  = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable   = Table.FromList(DateList, Splitter.SplitByNothing(), {"Date"}),
    Typed     = Table.TransformColumnTypes(ToTable, {{"Date", type date}}),
    AddYear   = Table.AddColumn(Typed, "Year", each Date.Year([Date]), Int64.Type),
    AddMonth  = Table.AddColumn(AddYear, "MonthStart", each Date.StartOfMonth([Date]), type date),
    AddYM     = Table.AddColumn(AddMonth, "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)
in
    AddYM
