import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

import com.helger.diver.api.coord.DVRCoordinate;
import com.helger.io.resource.ClassPathResource;
import com.helger.io.resource.FileSystemResource;
import com.helger.io.resource.IReadableResource;
import com.helger.json.JsonObject;
import com.helger.json.serialize.JsonWriterSettings;
import com.helger.phive.api.execute.ValidationExecutionManager;
import com.helger.phive.api.executorset.ValidationExecutorSet;
import com.helger.phive.api.executorset.status.ValidationExecutorSetStatus;
import com.helger.phive.api.validity.IValidityDeterminator;
import com.helger.phive.result.json.PhiveJsonHelper;
import com.helger.phive.result.xml.PhiveXMLHelper;
import com.helger.phive.xml.schematron.ValidationExecutorSchematron;
import com.helger.phive.xml.source.IValidationSourceXML;
import com.helger.phive.xml.source.ValidationSourceXML;
import com.helger.phive.xml.xsd.ValidationExecutorXSD;
import com.helger.xml.microdom.MicroElement;
import com.helger.xml.microdom.serialize.MicroWriter;

/** Capture both native bindings of one phive XSD or Schematron validation result. */
public final class PhiveReport {
    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.US);
        if (args.length != 2 && args.length != 4) {
            throw new IllegalArgumentException("Expected output XML, output JSON and optional stylesheet and input XML");
        }
        boolean useSchematron = args.length == 4;
        IReadableResource source = useSchematron ? new FileSystemResource(args[3])
                : new ClassPathResource("test/schema1.xml");
        var ruleset = new ValidationExecutorSet<IValidationSourceXML>(
                DVRCoordinate.create("org.example.odar", useSchematron ? "xrechnung-ubl" : "pilot-xsd", "1.0"),
                useSchematron ? "XRechnung UBL 3.0.2" : "ODAR synthetic XSD test",
                ValidationExecutorSetStatus.createValidNow());
        if (useSchematron) {
            ruleset.addExecutor(ValidationExecutorSchematron.createXSLT(new FileSystemResource(args[2]), null));
        } else {
            ruleset.addExecutor(ValidationExecutorXSD.create(new ClassPathResource("test/schema1.xsd")));
        }
        var result = ValidationExecutionManager.executeValidation(IValidityDeterminator.createDefault(),
                ruleset, ValidationSourceXML.create(source));
        if (!result.containsAtLeastOneError()) {
            throw new IllegalStateException("Expected the test input to report a rule error");
        }

        var xml = new MicroElement("validationResults");
        PhiveXMLHelper.applyValidationResultList(xml, ruleset, result, Locale.US);
        var json = new JsonObject();
        PhiveJsonHelper.applyValidationResultList(json, ruleset, result, Locale.US);
        String localUri = source.getAsURL().toExternalForm();
        String documentName = useSchematron ? Path.of(args[3]).getFileName().toString() : "test/schema1.xml";
        Files.writeString(Path.of(args[0]), MicroWriter.getNodeAsString(xml)
                .replace(localUri, documentName).stripTrailing() + "\n");
        Files.writeString(Path.of(args[1]), json.getAsJsonString(JsonWriterSettings.DEFAULT_SETTINGS_FORMATTED)
                .replace(localUri, documentName).stripTrailing() + "\n");
    }
}
