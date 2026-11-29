<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
                xmlns:svrl="http://purl.oclc.org/dsdl/svrl" version="3.0">
  <xsl:template match="/">
    <svrl:schematron-output>
      <svrl:failed-assert id="ODAR-SKIP-CONTROL" flag="fatal" location="/*" test="false()">
        <svrl:text>This finding is emitted only if the final ruleset runs.</svrl:text>
      </svrl:failed-assert>
    </svrl:schematron-output>
  </xsl:template>
</xsl:stylesheet>
