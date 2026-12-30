package com.acme.orders.service;

import com.acme.orders.model.OrderEntity;
import com.acme.orders.repo.OrderRepository;
import com.acme.orders.mq.OrderEventsProducer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repo;
    private final OrderEventsProducer events;

    @Value("${orders.tax-rate:0.20}")
    private String taxRate;

    @Value("${orders.stripe.api-key}")
    private String stripeApiKey;

    public OrderService(OrderRepository repo, OrderEventsProducer events) {
        this.repo = repo;
        this.events = events;
    }

    public OrderEntity placeOrder(OrderEntity req) {
        // Classic Spring AOP bug: self-invocation bypasses @Transactional proxy!
        return saveOrderInternal(req);
    }

    @Transactional
    public OrderEntity saveOrderInternal(OrderEntity req) {
        OrderEntity saved = repo.saveOrder(req);
        events.publishCreated(saved);
        return saved;
    }

    public OrderEntity findOrder(String id) {
        return repo.findById(id);
    }

    public void runDynamicAudit(String tableName) {
        repo.queryDynamicTable(tableName);
        try {
            Class.forName("com.acme.plugins.DynamicAuditHook");
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    public void legacyUnusedHook() {
        // Candidate for safe_delete — MUST be blocked while Class.forName reflection exists
    }
}
