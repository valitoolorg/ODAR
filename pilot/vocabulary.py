"""Explicit mappings for native properties retained as ODAR evidence."""


def names(pairs):
    return dict(pair.split(":", 1) for pair in pairs.split())


VALITOOL_NAMES = names("""
    fileName:inputFilename documentNumber:documentIdentifier documentDateTime:documentDate
    documentSeller:sellerName documentSellerCountry:sellerCountryCode documentBuyerCountry:buyerCountryCode
    checkDateTime:validationTimestamp checkMode:validationMode languageCode:reportLanguage
    checkerVersionPDF:pdfEngineVersion checkerVersionXML:xmlEngineVersion disclaimer:disclaimer
    sellerID:sellerIdentifier sellerVATID:sellerVatIdentifier sellerTaxID:sellerTaxIdentifier
    buyerID:buyerIdentifier invoicerID:invoicerIdentifier invoiceeID:invoiceeIdentifier
    sellerElectronicAddress:sellerElectronicAddress buyerElectronicAddress:buyerElectronicAddress
    invoicerElectronicAddress:invoicerElectronicAddress invoiceeElectronicAddress:invoiceeElectronicAddress
    isValid:producerValidity assessmentCode:policyAssessmentCode foundFlavour:detectedPdfProfile
    isValidFileEmbedding:embeddingValidity isValidFilename:embeddedFilenameValidity
    isValidXMP:metadataValidity canExtractXML:payloadExtractionOutcome
    guidelineFromXML:declaredGuidelineIdentifier versionFromXML:detectedSyntaxVersion
    versionCode:detectedProfileIdentifier documentTypeFromXML:detectedDocumentType
    variantFromXML:detectedSyntaxBinding isValidXML:xmlValidity hasWarnings:warningPresent
    isValidSchema:schemaValidity isValidNamespaces:namespaceValidity isValidEncoding:encodingValidity
    isValidCodelists:codeListValidity isValidProfile:profileValidity isValidFormat:syntaxValidity
    isValidVAT:vatValidity isValidBusinessRules:businessRuleValidity
    errorCounter:producerFindingOrdinal errorType:producerSeverityCode errorCategory:producerFindingCategoryCode
    errorDescription:producerFindingMessage errorNumber:producerDiagnosticCode errorCode:producerRuleIdentifier
    ruleCategory:ruleCategoryCode vatAssessmentCode:vatAssessmentCode acceptanceImpact:acceptanceImpact
    errorProfile:findingProfileIdentifier lineNumber:reportedLine value:observedValue
    nodeName:reportedNodeName attributeName:reportedAttributeName xPath:reportedXPath columnNumber:reportedColumn
    errorTypeDE:producerSeverityLabel testID:producerTestIdentifier
    originalErrormessage:underlyingErrorMessage originalTestmessage:underlyingRuleMessage
    relatedBT:relatedBusinessTermIdentifier
    currency:currencyCode calculated:calculatedValue stated:statedValue difference:valueDifference
    tolerance:toleranceValue toleranceSource:toleranceBasis facturXContributions:calculationContributionCount
    amount:factAmount text:factText count:factCount number:operandNumber code:operandCode
""")

LAYERED_NAMES = names("""
    validationDateTime:validationTimestamp success:producerValidity interrupted:validationInterrupted
    mostSevereErrorLevel:producerHighestSeverityCode durationMS:validationDuration
    sourceTypeID:representationKind systemID:representationIdentifier partialSource:representationPartial
    payloadBase64:representationBytes vesid:rulesetIdentifier name:rulesetName deprecated:rulesetDeprecated
    status:rulesetLifecycle lastModification:rulesetModifiedAt type:lifecycleStatusCode
    displayName:lifecycleStatusLabel validFrom:applicableFrom validTo:applicableUntil
    deprecationReason:deprecationReason replacementVesid:replacementRulesetIdentifier
    validity:producerCheckOutcome artifactType:ruleArtifactKind artifactPathType:ruleArtifactLocatorKind
    artifactPath:ruleArtifactLocator errorDateTime:findingTimestamp errorLevel:producerSeverityCode
    errorID:producerRuleIdentifier errorFieldName:reportedFindingPath errorLocation:reportedLocation
    errorText:producerFindingMessage test:testExpression errorLocationObj:reportedCoordinates
    resource:reportedResource line:reportedLine col:reportedColumn
    exception:executionException class:exceptionType message:exceptionMessage stackTrace:exceptionStackTrace
    invocationDateTime:serviceInvocationTimestamp invocationDurationMillis:serviceInvocationDurationMillis
    SyntaxID:detectedSyntaxIdentifier SyntaxVersion:detectedSyntaxVersion SenderID:senderIdentifier
    ReceiverID:receiverIdentifier DocTypeID:declaredDocumentTypeIdentifier ProcessID:declaredProcessIdentifier
    CustomizationID:declaredCustomizationIdentifier BusinessDocumentID:documentIdentifier
    SenderName:senderName SenderCountryCode:senderCountryCode ReceiverName:receiverName
    ReceiverCountryCode:receiverCountryCode VESID:requestedRulesetSelector ProfileName:detectedProfileName
    Flag:documentClassificationFlag Wrapper:envelopeKind
""")
BATCH_NAMES = names("""
    validationReports:batchValidationResults featureReports:batchFeatureResults
    repairReports:batchRepairResults duration:validationDuration
""")
RULE_NAMES = names("description:ruleDescription object:evaluatedObjectType test:testExpression")
CALCULATION_GROUPS = names("calculationData:calculationData fact:calculationFact operand:calculationOperand")
PDF_CONTEXT_FORMAT = "VERAPDF_CONTEXT"
LOCATION_NAMES = names("additionalContext:objectLocationContext originalErrormessage:underlyingErrorMessage")
CHECK_EVIDENCE_NAMES = names("""
    info:checkEvidence version:documentGeneration profile:checkedProfileIdentifier
    validator:checkExecutionEngine rules:ruleCounts fired:firedRuleCount failed:failedRuleCount
    duration:validationDuration signature:pdfGenerationToolHint
""")
SUMMARY_NAMES = names("code:producerRuleIdentifier severity:producerSeverityCode message:producerFindingMessage location:reportedLocation")

# Match within each mapped group. Scope disambiguates shared terms with different native labels.
NATIVE_BINDINGS = (VALITOOL_NAMES, LAYERED_NAMES, BATCH_NAMES, RULE_NAMES, CALCULATION_GROUPS,
                   LOCATION_NAMES, CHECK_EVIDENCE_NAMES, SUMMARY_NAMES)


def matching_names(native_name):
    return {native_name, *(binding.get(native_name, native_name) for binding in NATIVE_BINDINGS)}
