import FormalizeLawKR

open FormalizeLawKR.Tax.IncomeTax
open FormalizeLawKR.Tax.CapitalGains
open FormalizeLawKR.Tax.STCL
open FormalizeLawKR.Tax.Inheritance
open FormalizeLawKR.Tax.VAT
open FormalizeLawKR.Tax.CorporateTax
open FormalizeLawKR.Tax.PropertyTax
open FormalizeLawKR.Tax.BasicTax
open FormalizeLawKR.Tax.International
open FormalizeLawKR.CapitalMarkets

private def parseBool01 (s : String) : Except String Bool :=
  match s with
  | "0" => .ok false
  | "1" => .ok true
  | _ => .error s!"expected '0' or '1', got '{s}'"

private def parseNatArg (label s : String) : Except String Nat :=
  match s.toNat? with
  | some n => .ok n
  | none => .error s!"invalid natural number for {label}: '{s}'"

private def evalTokens : List String → Except String String
  | ["SETTLEMENT", grossS, exS, socS, credS, debS, cultS, mktS, trnS, chdS] => do
    let gross ← parseNatArg "gross" grossS
    let exemptions ← parseNatArg "exemptions" exS
    let socialIns ← parseNatArg "socialIns" socS
    let credit ← parseNatArg "credit" credS
    let debit ← parseNatArg "debit" debS
    let culture ← parseNatArg "culture" cultS
    let market ← parseNatArg "market" mktS
    let transit ← parseNatArg "transit" trnS
    let children ← parseNatArg "children" chdS
    let inp : YearEndInput :=
      { grossSalary := gross
        numPersonalExemptions := exemptions
        numChildren := children
        socialInsuranceDeduction := socialIns
        cardSpending :=
          { grossSalary := gross
            creditCard := credit
            debitAndCash := debit
            cultureSports := culture
            traditionalMarket := market
            publicTransit := transit } }
    return toString (computeYearEndSettlement inp).determinedTax
  | ["ART62", finS, othS, dedS] => do
    let financial ← parseNatArg "financial" finS
    let other ← parseNatArg "other" othS
    let deductions ← parseNatArg "deductions" dedS
    let inp : FinancialIncomeInput :=
      { financialIncome := financial
        otherComprehensiveIncome := other
        deductions := deductions }
    return toString (art62Tax inp)
  | ["CAPGAINS", saleS, acqS, holdS, resS, oneHS, regMS] => do
    let sale ← parseNatArg "sale" saleS
    let acq ← parseNatArg "acq" acqS
    let holdYrs ← parseNatArg "holdYrs" holdS
    let resYrs ← parseNatArg "resYrs" resS
    let oneHouse ← parseBool01 oneHS
    let regMulti ← parseBool01 regMS
    let inp : CapitalGainsInput :=
      { salePrice := sale
        acquisitionAndExpenses := acq
        holdingYears := holdYrs
        residenceYears := resYrs
        isOneHouseExempt := oneHouse
        isRegulatedMultiHome := regMulti }
    return toString (computeCapitalGainsTax inp).determinedTax
  | ["AMT", taxBeforeS, floorS, credS] => do
    let taxBefore ← parseNatArg "taxBefore" taxBeforeS
    let amtFloor ← parseNatArg "amtFloor" floorS
    let credit ← parseNatArg "credit" credS
    let inp : AmtInput :=
      { taxBeforeStcl := taxBefore
        amtFloor := amtFloor
        amtSubjectCredit := credit }
    let res := applyMinimumTax inp
    return s!"{res.taxAfterAmt},{res.appliedCredit},{res.disallowedCarryforward}"
  | ["MIXEDUSE", saleS, acqS, resAreaS, commAreaS, oneHS] => do
    let sale ← parseNatArg "sale" saleS
    let acq ← parseNatArg "acq" acqS
    let resArea ← parseNatArg "resArea" resAreaS
    let commArea ← parseNatArg "commArea" commAreaS
    let oneHouse ← parseBool01 oneHS
    let inp : MixedUseInput :=
      { salePrice := sale
        acquisitionCost := acq
        residentialArea := resArea
        commercialArea := commArea
        isOneHouseExemptEligible := oneHouse }
    return toString (mixedUseTaxableGain inp)
  | ["INHERITANCE", netEstateS, priorGiftS, priorTaxS, dedS] => do
    let netEstate ← parseNatArg "netEstate" netEstateS
    let priorGift ← parseNatArg "priorGift" priorGiftS
    let priorTax ← parseNatArg "priorTax" priorTaxS
    let deductions ← parseNatArg "deductions" dedS
    let inp : InheritanceInput :=
      { netEstate := netEstate
        priorGiftWithin10Yrs := priorGift
        priorGiftTaxPaid := priorTax
        deductions := deductions }
    let res := computeInheritanceTax inp
    return s!"{res.finalTax},{res.appliedCredit}"
  | ["VAT_COMMON", commonInputS, taxableS, exemptS] => do
    let commonInput ← parseNatArg "commonInputTax" commonInputS
    let taxable ← parseNatArg "taxableSupply" taxableS
    let exempt ← parseNatArg "exemptSupply" exemptS
    let inp : CommonInputTaxInput :=
      { commonInputTax := commonInput
        taxableSupply := taxable
        exemptSupply := exempt
        commonSupplyTotal := taxable + exempt }
    return toString (nonDeductibleInputTax inp)
  | ["VAT_SIMPLE", annualSupplyS, vaRatePctS] => do
    let annualSupply ← parseNatArg "annualSupply" annualSupplyS
    let vaRatePct ← parseNatArg "vaRatePct" vaRatePctS
    return toString (simplifiedVatPayable annualSupply vaRatePct)
  | ["CIT", incomeS, lossS, isSmeS] => do
    let income ← parseNatArg "income" incomeS
    let lossCarryforward ← parseNatArg "lossCarryforward" lossS
    let isSme ← parseBool01 isSmeS
    let taxBase := citTaxBaseAfterLoss income lossCarryforward isSme
    let citTax := citProgressive taxBase
    return s!"{taxBase},{citTax}"
  | ["CRET", officialPriceS, isSingleHomeS, fmvRatioPctS, is3OrMoreS, ageS, holdYrsS, priorTaxS] => do
    let officialPrice ← parseNatArg "officialPrice" officialPriceS
    let isSingleHome ← parseBool01 isSingleHomeS
    let fmvRatioPct ← parseNatArg "fmvRatioPct" fmvRatioPctS
    let is3OrMore ← parseBool01 is3OrMoreS
    let age ← parseNatArg "age" ageS
    let holdYrs ← parseNatArg "holdYrs" holdYrsS
    let priorTax ← parseNatArg "priorTax" priorTaxS
    let taxBase := cretTaxBase officialPrice isSingleHome fmvRatioPct
    let calcTax := cretCalculatedTax taxBase (if is3OrMore then 3 else 1)
    let afterCredits := applyCredits calcTax isSingleHome age holdYrs
    let finalCretTax := applyBurdenCap afterCredits priorTax
    return toString finalCretTax
  | ["PENALTY", unreportedTaxS, isNonFilingS, isFraudS, monthsLateS] => do
    let unreportedTax ← parseNatArg "unreportedTax" unreportedTaxS
    let isNonFiling ← parseBool01 isNonFilingS
    let isFraud ← parseBool01 isFraudS
    let monthsLate ← parseNatArg "monthsLate" monthsLateS
    let kind : PenaltyKind := if isNonFiling then .nonFiling else .underReporting
    return toString (netPenalty kind isFraud monthsLate unreportedTax)
  | ["THINCAP", totalInterestS, debtS, equityS, isFinancialS] => do
    let totalInterest ← parseNatArg "totalInterest" totalInterestS
    let debt ← parseNatArg "debt" debtS
    let equity ← parseNatArg "equity" equityS
    let isFinancial ← parseBool01 isFinancialS
    return toString (nonDeductibleInterest totalInterest debt equity isFinancial)
  | ["CAPMKTS_5PCT", holdingBpsS] => do
    let holdingBps ← parseNatArg "holdingBps" holdingBpsS
    return if requiresInitial5PctReport holdingBps then "1" else "0"
  | ["CAPMKTS_TENDER", offMarketS, monthsS, counterpartiesS, bpsS] => do
    let offMarket ← parseBool01 offMarketS
    let months ← parseNatArg "months" monthsS
    let counterparties ← parseNatArg "counterparties" counterpartiesS
    let bps ← parseNatArg "bps" bpsS
    let acq : OffMarketAcquisition :=
      { offMarket := offMarket
        periodMonths := months
        counterpartyCount := counterparties
        resultingCombinedBps := bps }
    return if requiresMandatoryTenderOffer acq then "1" else "0"
  | cmd :: rest =>
    .error s!"malformed command '{cmd}' with {rest.length} argument(s)"
  | [] =>
    .error "empty command"

private def splitWhitespace (s : String) : List String :=
  (s.splitOn " ").foldr (fun part acc => (part.splitOn "\t") ++ acc) []
    |>.filter (fun tok => !tok.isEmpty)

private partial def processBatch (stdin stdout : IO.FS.Stream) (lineNo : Nat) : IO UInt32 := do
  let line ← stdin.getLine
  if line.isEmpty then
    return 0
  let trimmed := line.trimAscii.toString
  if trimmed.isEmpty then
    processBatch stdin stdout (lineNo + 1)
  else
    let tokens := splitWhitespace trimmed
    match evalTokens tokens with
    | .ok out =>
      stdout.putStrLn out
      processBatch stdin stdout (lineNo + 1)
    | .error msg =>
      IO.eprintln s!"Error on line {lineNo}: {msg} (input: '{trimmed}')"
      return 1

def main (args : List String) : IO UInt32 := do
  match args with
  | [] =>
    IO.println "formalizelaw-kr-eval ready"
    return 0
  | ["--batch"] =>
    let stdin ← IO.getStdin
    let stdout ← IO.getStdout
    processBatch stdin stdout 1
  | _ =>
    IO.eprintln s!"Unknown arguments: {String.intercalate " " args}. Usage: formalizelaw-kr-eval [--batch]"
    return 2
