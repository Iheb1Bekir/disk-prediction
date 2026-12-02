package tn.isima.p01.mr1;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.lib.input.FileSplit;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

import tn.isima.p01.common.Dates;
import tn.isima.p01.common.DiskDayKey;
import tn.isima.p01.common.ObservationWritable;
import tn.isima.p01.common.RawRecordParser;

/**
 * MR1 mapper: parses one original CSV line with the header of its own file (read once per split, so any split of
 * any file is handled), validates it, writes rejects with their reason and source link to rejected/, and emits
 * valid observations keyed by (serial, date) for the secondary sort.
 */
public class Mr1Mapper extends Mapper<LongWritable, Text, DiskDayKey, ObservationWritable> {
    static final String G_REJECT = "MR1 rejected by reason";
    static final String G_MISSING_VALUE = "MR1 missing values in valid records";
    static final String G_MISSING_COLUMN = "MR1 attribute column absent (files)";
    private static final Pattern FILE_DATE = Pattern.compile("^(\\d{4}-\\d{2}-\\d{2})");

    private RawRecordParser parser;
    private String sourceFile;
    private String[] attrs;
    private MultipleOutputs<DiskDayKey, ObservationWritable> mos;  // generic write(name, k, v, path) for the rejected side output
    private final DiskDayKey outKey = new DiskDayKey();
    private final Text outText = new Text();

    @Override
    protected void setup(Context ctx) throws IOException {
        Configuration conf = ctx.getConfiguration();
        attrs = conf.getStrings(Mr1Driver.CONF_ATTRIBUTES);
        String modelsConf = conf.get(Mr1Driver.CONF_MODELS, "*");
        Set<String> models = "*".equals(modelsConf.trim()) ? null
                : new HashSet<String>(Arrays.asList(conf.getTrimmedStrings(Mr1Driver.CONF_MODELS)));
        FileSplit split = (FileSplit) ctx.getInputSplit();
        Path path = split.getPath();
        sourceFile = path.getName();
        FileSystem fs = path.getFileSystem(conf);
        String header;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(fs.open(path), StandardCharsets.UTF_8))) {
            header = r.readLine();
        }
        Matcher m = FILE_DATE.matcher(sourceFile);
        int fileDay = Integer.MIN_VALUE;
        if (m.find()) {
            try {
                fileDay = Dates.parse(m.group(1));
            } catch (IllegalArgumentException ignored) {
                fileDay = Integer.MIN_VALUE;
            }
        }
        parser = new RawRecordParser(header, attrs, models, Dates.parse(conf.get(Mr1Driver.CONF_START)),
                Dates.parse(conf.get(Mr1Driver.CONF_END)), fileDay);
        if (split.getStart() == 0) {
            for (String a : parser.missingAttributeColumns()) {
                ctx.getCounter(G_MISSING_COLUMN, a).increment(1);
            }
        }
        mos = new MultipleOutputs<DiskDayKey, ObservationWritable>(ctx);
    }

    @Override
    protected void map(LongWritable offset, Text line, Context ctx) throws IOException, InterruptedException {
        ctx.getCounter(Mr1Counter.INPUT_LINES).increment(1);
        try {
            Text.validateUTF8(line.getBytes(), 0, line.getLength());
        } catch (MalformedInputException e) {
            reject(ctx, RawRecordParser.Reason.ENCODING_ERROR, offset.get(), "invalid UTF-8", line.toString());
            return;
        }
        String s = line.toString();
        if (offset.get() == 0 || parser.isHeader(s)) {
            ctx.getCounter(Mr1Counter.HEADER_LINES).increment(1);
            return;
        }
        RawRecordParser.Result r = parser.parse(s, sourceFile, offset.get());
        if (r.filtered) {
            ctx.getCounter(Mr1Counter.FILTERED_OUT_OF_SCOPE_MODEL).increment(1);
            return;
        }
        if (r.reason != null) {
            reject(ctx, r.reason, offset.get(), r.detail, s);
            return;
        }
        ctx.getCounter(Mr1Counter.VALID_RECORDS).increment(1);
        if (r.capacityUnknown) {
            ctx.getCounter(Mr1Counter.CAPACITY_UNKNOWN).increment(1);
        }
        for (int a = 0; a < attrs.length; a++) {
            if (!r.obs.isPresent(a)) {
                ctx.getCounter(G_MISSING_VALUE, attrs[a]).increment(1);
            }
        }
        outKey.set(r.serial, r.obs.getEpochDay());
        ctx.write(outKey, r.obs);
    }

    private void reject(Context ctx, RawRecordParser.Reason reason, long offset, String detail, String raw)
            throws IOException, InterruptedException {
        ctx.getCounter(Mr1Counter.REJECTED_RECORDS).increment(1);
        ctx.getCounter(G_REJECT, reason.name()).increment(1);
        outText.set(reason.name() + '\t' + sourceFile + '\t' + offset + '\t' + detail + '\t' + raw.replace('\t', ' '));
        mos.write(Mr1Driver.OUT_REJECTED, NullWritable.get(), outText, "rejected/part");
    }

    @Override
    protected void cleanup(Context ctx) throws IOException, InterruptedException {
        mos.close();
    }
}
