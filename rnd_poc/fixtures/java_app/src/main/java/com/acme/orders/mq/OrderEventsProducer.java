package com.acme.orders.mq;

import com.acme.orders.model.OrderEntity;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsProducer {
    public void publishCreated(OrderEntity order) {
        kafkaTemplate.send("orders.created", order.getId(), order);
    }

    @KafkaListener(topics = "orders.retry", groupId = "orders-svc")
    public void onRetry(String payload) {
        // retry handler
    }
}
