import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;

import org.kosit.conformatron.source.ReadResource;
import org.kosit.conformatron.source.Resource;
import org.kosit.cvr.report.CvrProfile;

class CheckCvr {
    public static void main(String[] args) throws Exception {
        var xsd = SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI).newSchema(Path.of(args[0]).toFile());
        for (int index = 1; index < args.length; index++) {
            var path = Path.of(args[index]);
            xsd.newValidator().validate(new StreamSource(path.toFile()));
            var result = CvrProfile.validate(ReadResource.inMemoryUnchecked(
                    Resource.of(path.getFileName().toString(), Files.readAllBytes(path))));
            if (!result.containsNoError()) {
                System.err.println(result.schemaDetections());
                System.err.println(result.schematronDetections());
                throw new IllegalStateException("KoSIT CVR profile rejected " + path.getFileName());
            }
            System.out.println("KoSIT CVR XSD and Schematron accepted " + path.getFileName());
        }
    }
}
