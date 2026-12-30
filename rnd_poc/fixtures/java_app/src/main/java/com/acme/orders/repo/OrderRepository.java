package com.acme.orders.repo;

import com.acme.orders.model.OrderEntity;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {
    @Query("SELECT o FROM OrderEntity o WHERE o.total > :minTotal")
    public OrderEntity findHighValue(String minTotal) {
        return null;
    }

    public OrderEntity saveOrder(OrderEntity req) {
        String sql = "INSERT INTO orders (id, total, status) VALUES (?, ?, ?)";
        return req;
    }

    public OrderEntity findById(String id) {
        String sql = "SELECT id, total, status FROM orders WHERE id = ?";
        return null;
    }

    public void queryDynamicTable(String tableName) {
        String sql = "SELECT count(*) FROM " + tableName;
    }
}
