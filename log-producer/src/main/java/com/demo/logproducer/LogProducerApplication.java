package com.demo.logproducer;

import jakarta.annotation.PostConstruct;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@RestController
@EnableScheduling
public class LogProducerApplication {
    private static final Logger logger = LoggerFactory.getLogger("order-service");

    public static void main(String[] args) {
        SpringApplication.run(LogProducerApplication.class, args);
    }

    @PostConstruct
    public void init() {
        logger.info("order-service started");
    }

    @GetMapping("/generate-error")
    public String genError() {
        try {
            throw new RuntimeException("Simulated DB connection timeout");
        } catch (Exception e) {
            logger.error("Exception in OrderProcessor: {}", e.toString(), e);
            logger.error("org.apache.solr.common.SolrException: ERROR: [doc=12345] Unknown field 'product_colour'");
            logger.error("o.a.s.c.S.Request [admin] webapp=/solr path=/select params={q=name:iphone&rows=20} hits=120995 status=0 QTime=4522");
            return "logged";
        }
    }

    @Scheduled(fixedRate = 60000)
    public void heartbeat() {
        logger.info("Processed orders= {}", (int)(Math.random()*100));
    }
}

